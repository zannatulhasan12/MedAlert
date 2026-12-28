# MedAlert system design

December 28, 2026

This is the Phase 2 design for MedAlert, in 10 parts.

## Part 1. System architecture

MedAlert is one website, one backend and one database. The website never touches the database directly, so no one can skip the rules.

![Every request passes through the backend before it reaches the data (MedAlert architecture)](images/1-architecture.png)

Normal user · Pharmacy owner and staff · Super Admin\
Frontend: the website people see (React) · Medicine Assistant · search, cabinet, reminders · Pharmacy · stock, sales, suppliers · Platform admin · users, medicine checks\
Backend: the brain that applies every rule (Python, FastAPI) · Routes · receive the request, check it, check who is asking · Services · all business rules live here, such as FEFO · Models · read and save data (SQLAlchemy) · Scheduled jobs · expiry and low-stock checks · that nobody has to click · AI and data science · demand forecasts · and the AI assistant\
Database (PostgreSQL) · all records: users, medicines, batches, sales · File storage · photos and invoices\
API: a request goes down, an answer comes back up

### What each part does

| Part | Its job | Built in |
| --- | --- | --- |
| Frontend (React) | Shows pages and forms, and sends what the user does to the backend | Started in Phase 1 |
| Backend (FastAPI) | Checks every request, applies the rules, sends back an answer | Started in Phase 1 |
| Database (PostgreSQL) | Keeps all records safe, even when the PC is off | Connected in Phase 1 |
| File storage | Keeps medicine photos and invoice files. The database stores only where each file is | When photos are added |
| Scheduled jobs | Run by themselves, for example a daily check for medicines close to expiry | With notifications |
| AI and data science | Learns from past sales to estimate future demand, and answers questions about stock | After sales data exists |

### Inside the backend: three layers

Each layer has one job, so you always know where a piece of code belongs.

| Layer | Its one job | Folder |
| --- | --- | --- |
| Routes | Receive the request, check the data is valid and check who is asking | `backend/app/api/` |
| Services | Apply the business rules, such as “never sell an expired batch” | `backend/app/services/` |
| Models | Describe the tables, and read and save records | `backend/app/models/` |

The scheduled jobs and the AI assistant also go through the services, so they follow the same rules and permissions as people do.

The roadmap also lists a `repositories/` folder for reading and saving data. Models do that job at first, and the folder is added only if that code grows large.

### Example: a cashier sells 25 tablets

1. **Frontend:** the cashier presses Confirm, and the page sends “sell 25 of this medicine” to the backend.
2. **Routes:** the backend checks that 25 is a valid number, and that this person is a cashier at this pharmacy.
3. **Services:** FEFO (First Expired, First Out) takes 20 from batch B001, which expires first, and 5 from B002.
4. **Models and database:** the sale and both stock changes are saved together. If anything fails, none of them is saved.
5. **Frontend:** the answer comes back, and the page shows the receipt.

### Decisions and why

| Decision | Why |
| --- | --- |
| One backend, not many small ones | It is easier to build, test and understand, and it can be split later if it ever needs to be |
| One website with separate areas for users, pharmacies and admins | They share the login, the design and the medicine information |
| One shared medicine list, but private cabinets and private pharmacy stock | Everyone sees the same medicine facts, and nobody sees another person’s or pharmacy’s records |
| Rules live in the backend, not in the page | A person can change what runs in their own browser, but not what runs on the backend |
| AI code stays in Python | Experiments and training live in the data-science folder, and the backend uses the finished result |

How people log in is decided in Part 6.

## Part 2. User types and permissions

Every account is a Normal User. A pharmacy role is added on top, and it works only inside that pharmacy.

![One login can have a different role in each place (example) (One account, several roles)](images/2-roles.png)

One person, one account · one email, one password\
Always: Normal User · own medicine cabinet and reminders, private to them\
At Pharmacy A: Cashier · sells at Branch 1 only\
At Pharmacy B: Pharmacist · sells and manages batches there

### The six roles

| Role | Where it works | Main job |
| --- | --- | --- |
| Normal User | Their own account | Search and scan medicines, keep a cabinet, track expiry, set reminders |
| Pharmacy Owner / Admin | Their pharmacy, all branches | Manage everything in the pharmacy, including staff |
| Pharmacist | Their branch or branches | Sell medicines, manage batches, watch expiry |
| Inventory Manager | Their branch or branches | Manage stock, suppliers and purchases |
| Cashier | Their branch or branches | Sell at the counter and give receipts |
| Super Admin | The MedAlert platform | Manage accounts and check the shared medicine information |

Clinics and hospitals use the same workspace and roles as a pharmacy. Someone without an account can search medicines and read about them, but must register to save anything.

### What each pharmacy role can do

| Action | Owner | Pharmacist | Inventory Manager | Cashier |
| --- | --- | --- | --- | --- |
| Search medicine information | Yes | Yes | Yes | Yes |
| Sell at the counter (POS) | Yes | Yes | No | Yes |
| Give a discount | Yes | If allowed | No | If allowed |
| Accept a return or cancel a sale | Yes | Yes | No | No |
| See sales history | All branches | Their branch | No | Their own sales |
| See stock | All branches | Their branch | Their branch | Only the quantity that can be sold |
| Add medicines and batches | Yes | Yes | Yes | No |
| Sell from a different batch than FEFO chose | Yes | If allowed | No | No |
| Correct a stock count | Yes | If allowed | Yes | No |
| See expiry and low-stock alerts | Yes | Yes | Yes | No |
| Manage suppliers and record purchases | Yes | No | Yes | No |
| Approve a purchase order | Yes | Yes | No | No |
| Approve a transfer between branches | Yes | No | No | No |
| See stock and expiry reports | Yes | Yes | Yes | No |
| See money reports, such as revenue and losses | Yes | No | No | No |
| Manage staff, roles and pharmacy settings | Yes | No | No | No |

“If allowed” is off at first. The owner can turn it on for one employee.

### What the Super Admin can do

- Manage user accounts and pharmacy accounts.
- Approve or correct entries in the shared medicine list.
- Handle reports of wrong medicine information.
- Change platform settings and see system activity.

The Super Admin does not see anyone’s private cabinet, or a pharmacy’s stock, sales and money. No one can choose this role when registering.

### Four safety rules

1. **No by default:** if a permission was not given, the answer is no.
2. **One pharmacy cannot see another:** each request is checked against the pharmacy the person works for.
3. **Changes are recorded:** giving or removing a role saves who did it and when.
4. **A pharmacy always has an owner:** the last owner cannot be removed.

Part 7 turns this table into the exact rules the backend checks.

## Part 3. Database tables and how they connect

MedAlert needs 51 tables in 8 groups. Each table holds one kind of thing, and tables point to each other instead of copying the same facts.

### Words to know

| Word | Meaning | Example |
| --- | --- | --- |
| Table | A list of one kind of thing | `medicines` |
| Row | One item in that list | One medicine |
| Primary key | A number that belongs to only one row | Medicine number 12 |
| Foreign key | A column that points to a row in another table | A batch says “I belong to inventory row 40” |
| One-to-many | One row here connects to many rows there | One pharmacy has many branches |
| ER diagram | A picture of the tables and their connections | The three pictures below |

### People, homes and pharmacies

![Homes and pharmacies share only the medicines table (ER diagram 1: people, homes and pharmacies)](images/3-er-people.png)

bar end: one row · fork end: many rows\
roles\
Cashier, Pharmacist and so on\
users\
one row per person\
pharmacy\_members\
who works where, in which role\
pharmacies\
one row per business\
personal\_medicine\_cabinets\
one private cabinet each\
member\_branches\
branches a member works in\
pharmacy\_branches\
one row per shop\
personal\_medicine\_items\
quantity and expiry at home\
medicines\
shared facts, no quantities\
inventory\
a medicine one branch sells\
personal\_reminders\
times the user sets\
medicine\_batches\
quantity and expiry in the shop

The left side is a person’s home and the right side is a pharmacy. They meet only at `medicines`, which holds general facts, so neither side can see the other’s private records.

### A sale

![Each sold tablet can be traced back to its batch (ER diagram 2: one sale of 25 tablets)](images/4-er-sale.png)

bar end: one row · fork end: many rows\
payments\
how the customer paid\
sales\
one row per receipt\
sale\_returns\
a return against a sale\
inventory\
the medicine in this branch\
sale\_items\
one receipt line: 25 tablets\
sale\_return\_items\
what came back, which batch\
medicine\_batches\
B001, B002, B003\
sale\_batch\_deductions\
20 from B001, 5 from B002\
stock\_transactions\
every plus and minus of stock

The customer sees one line, 25 tablets. The database also remembers that 20 came from batch B001 and 5 from B002, so a recall or a return can find the right batch.

### Buying and moving stock

![Stock enters a batch from a supplier or from another branch (ER diagram 3: buying stock and moving it between branches)](images/5-er-buying.png)

bar end: one row · fork end: many rows\
suppliers\
who the pharmacy buys from\
purchase\_orders\
one order to a supplier\
purchase\_order\_items\
medicines and amounts ordered\
goods\_receipts\
one delivery that arrived\
goods\_receipt\_items\
what really arrived, by batch\
stock\_transfers\
one move between branches\
stock\_transfer\_items\
exact batch and amount moved\
medicine\_batches\
stock ready to sell

An order is only a request. Stock goes up when the delivery is recorded, because that is when the real batch numbers and expiry dates are known.

### All 51 tables

**1. People and pharmacies (13)**

| Table | What one row is |
| --- | --- |
| `users` | One account. It also marks the few Super Admins |
| `user_sessions` | One browser where a person is logged in |
| `user_tokens` | One single-use link, to confirm an email or reset a password |
| `user_profiles` | A person’s name, photo and contact details |
| `user_settings` | A person’s choices, such as when to be told about expiry |
| `pharmacies` | One pharmacy business |
| `pharmacy_branches` | One shop of that business |
| `roles` | One pharmacy role, such as Cashier |
| `permissions` | One action, such as “sell at the counter” |
| `role_permissions` | One action that one role may do |
| `pharmacy_members` | One person working at one pharmacy, with their role |
| `member_branches` | One branch where that member works |
| `member_permissions` | One “if allowed” action the owner turned on for that member |

**2. Medicine information (8)**

| Table | What one row is |
| --- | --- |
| `medicines` | One product, with its brand name, generic name, strength and form |
| `medicine_categories` | One category |
| `manufacturers` | One company that makes medicines |
| `ingredients` | One active ingredient |
| `medicine_ingredients` | One ingredient inside one medicine, and how much |
| `medicine_identifiers` | One barcode or QR code of a medicine |
| `medicine_information_sources` | Where a fact came from, and when it was checked |
| `medicine_reports` | One report that some information is wrong |

**3. Personal medicines (4)**

| Table | What one row is |
| --- | --- |
| `personal_medicine_cabinets` | One person’s private cabinet |
| `personal_medicine_items` | One medicine at home, with its quantity and expiry date |
| `personal_reminders` | One reminder and its schedule |
| `reminder_logs` | One time a reminder was completed or missed |

**4. Pharmacy stock (6)**

| Table | What one row is |
| --- | --- |
| `inventory` | One medicine that one branch sells, with its reorder level |
| `medicine_batches` | One batch in one branch, with its quantity, expiry date and status |
| `stock_transactions` | One change of stock, up or down, and its reason |
| `stock_adjustments` | One correction made by a person, such as a broken bottle |
| `stock_transfers` | One move of stock from branch to branch |
| `stock_transfer_items` | One batch inside that move |

**5. Sales (6)**

| Table | What one row is |
| --- | --- |
| `sales` | One receipt |
| `sale_items` | One medicine on that receipt |
| `sale_batch_deductions` | How much of that line came from one batch |
| `payments` | One payment for a sale |
| `sale_returns` | One return or cancellation of a sale |
| `sale_return_items` | One returned medicine, its batch, and whether it can be sold again |

**6. Buying (6)**

| Table | What one row is |
| --- | --- |
| `suppliers` | One supplier of a pharmacy |
| `supplier_medicines` | One medicine that supplier offers, with its price and delivery time |
| `purchase_orders` | One order |
| `purchase_order_items` | One medicine on that order |
| `goods_receipts` | One delivery that arrived |
| `goods_receipt_items` | One batch in that delivery |

**7. Data science (5)**

| Table | What one row is |
| --- | --- |
| `sales_history` | One day’s total for one medicine in one branch, counted from the sales |
| `demand_forecasts` | One estimate of future sales |
| `forecast_evaluations` | How close past estimates were |
| `reorder_recommendations` | One suggestion to buy, and the reason |
| `expiry_risk_predictions` | One batch that may not sell before it expires |

**8. Platform (3)**

| Table | What one row is |
| --- | --- |
| `notifications` | One message to one person |
| `audit_logs` | One important action: who did it, and when |
| `uploaded_documents` | One uploaded file, such as an invoice, and where it is kept |

### Choices and why

| Choice | Why |
| --- | --- |
| The expiry date is kept on the batch or the home medicine, not in a separate expiry table | Two copies of one date could disagree |
| Total stock is added up from the batches | A separately saved total could become wrong |
| Every stock change also adds a row to `stock_transactions` | You can always answer “why is the count 75?” |
| Finished sales are never deleted | A return adds new rows, so the history stays complete |
| 10 tables were added to the original list of 41 | The plan’s features need them |

The 10 added tables are `user_sessions`, `user_tokens`, `role_permissions`, `member_branches`, `member_permissions`, `ingredients`, `medicine_reports`, `reminder_logs`, `supplier_medicines` and `goods_receipt_items`. No planned table was removed.

## Part 4. Exact database schema

The schema names every column of all 51 tables, what type it is, and which values are refused. It is written in the file [`schema.sql`](schema.sql).

### Types used

| Kind of value | Type | Why |
| --- | --- | --- |
| Row number (primary key) | `bigint`, made by the database | Never repeats |
| Words | `text` | No length to guess |
| Money | `numeric(12,2)` | Exact to the last paisa. Ordinary decimal numbers in code can be off by a tiny amount |
| Quantity | `integer` | Counts the smallest unit sold, such as one tablet |
| A day, such as an expiry date | `date` | Has no time in it |
| A moment, such as a sale | `timestamptz` | Correct in every time zone |

### One table explained: `medicine_batches`

| Column | Meaning | Rule |
| --- | --- | --- |
| `id` | Number of this batch row | Primary key |
| `inventory_id`, `branch_id` | Which medicine in which branch | Foreign key |
| `batch_number` | Printed on the package | Required |
| `expiry_date` | Printed on the package | Required |
| `quantity` | Units left | Never below 0 |
| `purchase_price` | Cost of one unit | Never below 0 |
| `status` | active, blocked or recalled | Only these three |

“Expired” is not stored as a status. The app compares the expiry date with today’s date, so it is never out of date. The selling price is on `inventory`, so one medicine has one price in a branch even when it comes from two batches.

### What the database itself refuses

The schema was built on a test PostgreSQL 16 with made-up data. Selling 25 tablets gave B001 = 0, B002 = 45 and B003 = 30, exactly as in the plan, and an expired batch was not touched. These 11 mistakes were all refused:

- Stock below zero
- The same sale sent twice
- Selling from another pharmacy’s batch
- Selling another pharmacy’s medicine
- Giving an employee another pharmacy’s branch
- Moving stock to another pharmacy
- Sending a transfer that nobody approved
- A stock change with no cause
- Marking a sample medicine as verified
- Two accounts with one email
- Saving the same medicine twice

### What the backend must check

The database cannot check these alone, so the services do, and each gets a test:

- A sale never uses an expired, blocked or recalled batch.
- The batches used add up to the quantity sold.
- Returned units are never more than sold units.
- Every change to a batch also adds a `stock_transactions` row.
- A pharmacy always keeps at least one owner.

## Part 5. API design

The API is the list of requests the website may send to the backend. Each request has a method, which says what to do, and an address, which says to what.

### The four methods

| Method | Meaning | Example |
| --- | --- | --- |
| `GET` | Read, change nothing | Show my cabinet |
| `POST` | Create something, or do an action | Add a medicine, make a sale |
| `PATCH` | Change part of something | Update the quantity |
| `DELETE` | Remove something | Delete a reminder |

### Rules for every address

- Every address starts with `/api`, and data is sent as JSON.
- A pharmacy address always contains the pharmacy and branch numbers, so the backend knows what to check.
- Long lists come in pages: `?page=1&page_size=20`, at most 100 at a time.
- Sales, returns and deliveries carry a `request_key`. If the same key arrives twice, the backend sends back the first result and does not do it again.
- Moments are sent in UTC and shown in the user’s time zone.

### Accounts (Phase 3)

| Request | What it does |
| --- | --- |
| `POST /api/auth/register` | Create an account |
| `POST /api/auth/verify-email` | Confirm the email address |
| `POST /api/auth/login` and `/logout` | Log in, log out |
| `POST /api/auth/forgot-password` and `/reset-password` | Send a reset link, set a new password |
| `GET`, `PATCH /api/me` | See or change my profile |
| `GET`, `PATCH /api/me/settings` | See or change my settings |
| `POST /api/pharmacies` | Register a pharmacy and become its owner |
| `GET`, `POST /api/pharmacies/{id}/branches` | List or add branches |
| `GET`, `POST /api/pharmacies/{id}/members` | List or invite staff |
| `PATCH /api/pharmacies/{id}/members/{id}` | Change a role, branches or permissions |

### Medicines and home cabinet (Phases 5 and 6)

| Request | What it does |
| --- | --- |
| `GET /api/medicines?search=` | Search by brand, generic name, ingredient, manufacturer or category |
| `GET /api/medicines/{id}` | One medicine, with its sources |
| `GET /api/medicines/by-code/{code}` | Find a scanned barcode |
| `POST /api/medicines` | Submit a new medicine for checking |
| `POST /api/medicines/{id}/reports` | Report wrong information |
| `GET`, `POST /api/me/cabinet/items` | See or add my medicines |
| `PATCH`, `DELETE /api/me/cabinet/items/{id}` | Change or remove one |
| `GET`, `POST /api/me/reminders` | See or add reminders |
| `POST /api/me/reminders/{id}/logs` | Mark as completed or missed |
| `GET /api/me/notifications` | See my notifications |
| `POST /api/files` | Upload a photo or invoice |
| `POST /api/assistant/medicine-questions` | Ask the medicine information assistant |

### Pharmacy (Phases 7 to 12)

These start with `/api/pharmacies/{id}/branches/{id}`, except the ones marked “pharmacy”, which start with `/api/pharmacies/{id}`.

| Request | What it does |
| --- | --- |
| `GET`, `POST /inventory` | See or add medicines the branch sells |
| `GET`, `POST /inventory/{id}/batches` | See or add batches |
| `PATCH /batches/{id}` | Block or recall a batch |
| `POST /stock-adjustments` | Correct a count |
| `GET /stock-transactions` | See every stock change |
| `GET /alerts` | Expiry and low-stock alerts |
| `POST /inventory-imports` | Check an Excel or CSV file and show a preview |
| `POST /inventory-imports/{id}/confirm` | Save the checked file |
| `GET`, `POST /suppliers` (pharmacy) | See or add suppliers |
| `GET`, `POST /purchase-orders` | See or create orders |
| `POST /purchase-orders/{id}/approve` | Approve an order |
| `POST /goods-receipts` | Record a delivery, which adds stock |
| `GET`, `POST /sales` | See sales, or make one |
| `POST /sales/{id}/returns` | Return items or cancel the sale |
| `GET`, `POST /stock-transfers` (pharmacy) | See or request transfers |
| `POST /stock-transfers/{id}/approve`, `/dispatch`, `/receive` | Move a transfer forward |
| `GET /forecasts` and `/recommendations` | See estimates and suggestions |
| `POST /assistant/questions` | Ask the inventory assistant |
| `GET /reports/stock`, `/reports/sales`, `/reports/money` (pharmacy) | See reports |

### Super Admin

| Request | What it does |
| --- | --- |
| `GET`, `PATCH /api/admin/users` and `/pharmacies` | See accounts, turn one off or on |
| `POST /api/admin/medicines/{id}/verify` or `/reject` | Decide on a submitted medicine |
| `GET`, `PATCH /api/admin/medicine-reports` | Handle reports of wrong information |
| `GET /api/admin/activity` | See system activity |

FastAPI makes a page at `/docs` that lists the finished requests, so this list and the code can be compared.

## Part 6. Login (authentication)

Authentication answers one question: who are you? MedAlert keeps its own accounts in its own database, and remembers a login with a secure cookie.

### How login works

1. The person types their email and password.
2. The backend finds the account and checks the password against the saved hash.
3. It makes a long random token, and saves only the token’s hash in `user_sessions`.
4. It gives the token to the browser in a cookie.
5. The browser sends the cookie with each request, so the backend knows who is asking.
6. Logging out deletes the row, and the token stops working at once.

A hash is a one-way scramble. The backend can check if a password matches it, but nobody can turn it back into the password.

### Settings

| Rule | Choice |
| --- | --- |
| Password hashing | Argon2, using the `pwdlib` package, as the [FastAPI guide](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) recommends |
| Password length | 12 to 128 characters |
| Cookie | `HttpOnly`, `Secure` and `SameSite=Lax`, so page scripts cannot read it. See the [OWASP session guide](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) |
| Requests from other websites | Any request that changes data is refused unless it comes from the MedAlert site |
| Login lasts | 7 days without use, 30 days at most |
| Wrong passwords | After 5 in a row, wait 15 minutes |
| Password reset link | Works once, for 30 minutes. Using it logs out every device |
| Email check link | Works once, for 24 hours |
| Super Admin | Made only with a command on the server, never from the website |

Wrong email and wrong password show the same message, “Email or password is not correct”, so strangers cannot find out who has an account.

### Why these choices

| Choice | Why |
| --- | --- |
| Own accounts, not Supabase Auth | The roadmap asks you to build registration, hashing and tokens in Phase 3, and it keeps everything in one database |
| A random token in a cookie, not a JWT | It can be cancelled at once, for example when an employee leaves. A JWT normally works until it runs out |

While you develop, the reset link is printed in the backend terminal. A real email service is chosen before the app goes online.

## Part 7. Who can do what (authorization)

Authorization answers the next question: are you allowed to do this? The same checks run on every pharmacy request, in the same order.

![A request must pass five checks before anything changes (The five checks on every pharmacy request)](images/6-five-checks.png)

Do it, and save everything together\
1\. Is the person logged in?\
2\. Do they work at this pharmacy?\
3\. Do they work in this branch?\
4\. Does their role allow this action?\
5\. Do the business rules allow it?\
no\
no\
no\
no\
no\
401: please log in\
404: not found\
404: not found\
403: you are not allowed\
409: such as not enough stock

Someone from another pharmacy gets “not found” instead of “not allowed”, so they cannot even learn that a record exists.

### Permission codes

These codes turn the Part 2 table into something the backend can check. “Ask” means the owner must turn it on for that person.

| Code | Owner | Pharmacist | Inventory Manager | Cashier |
| --- | --- | --- | --- | --- |
| `sales.create` | Yes | Yes | No | Yes |
| `sales.discount` | Yes | Ask | No | Ask |
| `sales.return` | Yes | Yes | No | No |
| `sales.view_own` | Yes | Yes | No | Yes |
| `sales.view_all` | Yes | Yes | No | No |
| `sales.choose_batch` | Yes | Ask | No | No |
| `stock.view` | Yes | Yes | Yes | No |
| `stock.adjust` | Yes | Ask | Yes | No |
| `batches.manage` | Yes | Yes | Yes | No |
| `alerts.view` | Yes | Yes | Yes | No |
| `purchasing.manage` | Yes | No | Yes | No |
| `purchasing.approve` | Yes | Yes | No | No |
| `transfers.request` | Yes | Yes | Yes | No |
| `transfers.approve` | Yes | No | No | No |
| `reports.stock` | Yes | Yes | Yes | No |
| `reports.money` | Yes | No | No | No |
| `staff.manage` | Yes | No | No | No |

The owner can use every branch. Everyone else can use only the branches in `member_branches`. A cashier sees how many units can be sold on the POS page, without `stock.view`.

### Other rules

- **Home records:** the backend always searches with the logged-in person’s own number, so no one can open another person’s cabinet or reminders.
- **Super Admin:** can use only the `/api/admin` addresses, and has no hidden access to pharmacies.
- **AI assistant:** uses the same checks as the person asking.
- **Hidden buttons are not security:** the page hides what a person cannot do, but the backend checks it every time.
- **Tests:** each code is tested with one role that may and one that may not, and with someone from another pharmacy.

## Part 8. Error handling

When something goes wrong, the person gets a clear message, nothing is half saved, and private details stay hidden.

### One shape for every error

```json
{
  "error": {
    "code": "not_enough_stock",
    "message": "Only 12 tablets can be sold.",
    "fields": {},
    "request_id": "a1b2c3"
  }
}
```

`code` is for the page, `message` is for the person, `fields` shows which form boxes are wrong, and `request_id` finds the same error in the logs.

### Which number means what

| Number | When | What the person sees |
| --- | --- | --- |
| 400 | The request cannot be read | Something was wrong with that request |
| 401 | Not logged in | Please log in |
| 403 | Logged in, but not allowed | You are not allowed to do this |
| 404 | It does not exist, or is not theirs | Not found |
| 409 | A rule says no | The reason, such as “This batch has expired” |
| 413 | The file is too big | The size limit |
| 422 | A form box is wrong | A message beside that box |
| 429 | Too many tries | Wait, then try again |
| 500 | A bug in MedAlert | Something went wrong, with the request number |

### Rules

- Services raise a clear error, such as `NotEnoughStock`, and one shared place turns it into the answer.
- A sale, return, delivery or transfer runs in one database transaction, so it is saved completely or not at all.
- Passwords, code and database details never appear in an error.
- Every page has a loading, empty and error state. If the internet drops during a sale, trying again sends the same `request_key`, so nothing is sold twice.

## Part 9. Logging

Logs are the app’s diary. MedAlert keeps two, because they answer different questions.

|  | App log | Audit log |
| --- | --- | --- |
| Question | Why did it break? | Who did this, and when? |
| Read by | The developer | The pharmacy owner, for their own pharmacy |
| Kept in | The terminal, and the hosting service when online | The `audit_logs` table |
| Kept for | 30 days | As long as the pharmacy exists |
| Can be changed | Yes | No, rows are only added |

### App log levels

| Level | Used for |
| --- | --- |
| INFO | A normal request: method, address, result, time taken |
| WARNING | Something unusual, such as many wrong passwords |
| ERROR | A bug, with the full technical details |

Every line has the request number, so one line from a person’s error message leads to the full story.

### What goes in the audit log

Sales, returns, stock corrections, new batches, deliveries, transfers, approvals, role and permission changes, medicine checks, and account changes by the Super Admin. The audit row is saved in the same transaction as the action, so one cannot exist without the other.

### Never written in any log

Passwords, tokens, cookies, reset links, and what is in a person’s home cabinet or reminders. The only exception is the reset link on your own PC during development.

## Part 10. Database migrations plan

A migration is a small file that changes the database one step, like a Git commit for tables. The tool is Alembic, and the files live in `backend/migrations/`.

### Which tables are made when

Tables are made when their phase starts, so each step is small and can be tested.

| Phase | Tables |
| --- | --- |
| 3. Accounts | The 13 people and pharmacy tables, `uploaded_documents`, `audit_logs` |
| 5. Medicine assistant | The 8 medicine tables, `personal_medicine_cabinets`, `personal_medicine_items`, `notifications` |
| 6. Reminders | `personal_reminders`, `reminder_logs` |
| 7. Pharmacy stock | `inventory`, `medicine_batches`, `stock_adjustments`, `stock_transactions` |
| 8. Buying | The 6 buying tables |
| 9. Sales | The 6 sales tables |
| 10. Branches | `stock_transfers`, `stock_transfer_items` |
| 11. Data science | The 5 data science tables |

`stock_transactions` starts in Phase 7 with only corrections and opening stock. Phases 8, 9 and 10 each add the column that links it to deliveries, sales and transfers.

### The steps for each change

| Step | Command | What it does |
| --- | --- | --- |
| 1 | Change the model in Python | Describes the new table or column |
| 2 | `alembic revision --autogenerate -m "add medicines"` | Compares the models with the database and writes a migration file |
| 3 | Read the file | Alembic’s [own guide](https://alembic.sqlalchemy.org/en/latest/autogenerate.html) says these files always need a check by a person |
| 4 | `alembic upgrade head` | Runs every migration that has not run yet |
| 5 | `alembic downgrade -1`, then upgrade again | Proves the step can be undone |
| 6 | Run the tests, then commit | Saves the model and the migration together |

### Rules

- A migration that is already on GitHub is never edited. A mistake is fixed with a new one.
- Tables are never changed by hand in pgAdmin or psql.
- Before a change to the real online database, a backup is made first.
- Starting data, such as roles and permission codes, comes from a migration. Sample medicines come from a separate script and are always marked as sample.

## Phase 2 is designed. What comes next

Phase 3 builds accounts: the first migration, registration, login, password reset, roles and staff.
