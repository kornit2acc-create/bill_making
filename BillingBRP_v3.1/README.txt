BILLING + ACCOUNTING (Boon Racing Pattaya)
==========================================

EVERYTHING STAYS IN ONE FOLDER
  The program, its Python environment and ALL your data live inside the folder you unzipped.
  Nothing is installed in your user folder, no desktop shortcut is created, no system settings are changed.

INSTALL OR UPGRADE (Windows 10/11) - the same steps every time
  1. Python 3.10 or newer must be installed (python.org, tick "Add python.exe to PATH"). Only needed once.
  2. Unzip the_final_billing_zip_v<version>.zip where you want the program to live (e.g. D:\Boon\).
     This gives a folder BillingBRP_v<version>. That folder IS the program - do not delete it afterwards.
  3. Open that folder and double-click install.bat  (needs internet).
       - It installs inside this same folder (.venv) and creates the shortcut "โปรแกรมทำบิล" in it
         (drag it to the desktop yourself if you want one there).
       - It finds OLDER copies of the program and cleans them up: earlier unzipped folders (also inside the
         folder "Extract All" makes, next to this folder, on the Desktop, in Downloads / Documents, or at the
         top of a drive), a BoonBilling folder in your user folder from versions 1.6 - 2.0, a copy that is
         still running. For each one:
           * their data (bills, accounting, users) is moved into this folder's billing\backup,
             the most recently used data wins,
           * a zip copy of every old data folder is kept in upgrade-copies (inside this folder),
           * the settings in config.json (PromptPay ID, shop name ...) are carried over,
           * then the old copies, their empty "Extract All" folders and their old desktop shortcuts are deleted,
             and older setup zips (the_final_billing_zip_v<older>.zip) are deleted so they cannot be installed
             by mistake.
         A NEWER version, a development folder (.git) or any folder that is not this program is never touched.
         Nothing new is written outside this folder.
       - If the install fails (for example no internet) nothing old is deleted.
  4. New PC only: open billing\config.json and set "promptpay_id" (phone 10 digits / tax ID 13 digits).

DAILY USE
  Shortcut "โปรแกรมทำบิล" (or run.bat in this folder) - start / open the program
  stop.bat - stop the background server
  Pages: ออกใบเสร็จ (make bills) · บัญชีรายรับ-รายจ่าย (calendar + summary) · ค้นหา (search) · ผู้ใช้ (admins)
  Dates are shown and typed as dd/mm/yyyy in Buddhist years (e.g. 01/12/2569).

VERSION
  Shown at the bottom of every page and in billing\VERSION.txt.
  The folder name shows it too: BillingBRP_v<version>.
  check_version.bat shows the installed version and the version that is running.

PAYMENT STATUS (income only)
  Every bill and every "other income" entry is either ชำระแล้ว (paid, green) or ยังไม่ชำระ (not paid yet, GREY).
  Set it with the switch "ชำระเงินแล้ว" on the bill page / "ได้รับเงินแล้ว" in the income form, or click the
  status label anywhere it is shown (summary lists, day list under the calendar, search) to flip it.
  The summary page shows the unpaid total, grey parts in the charts and a "ยังไม่ชำระ" column per category;
  the money boxes show the unpaid part and the profit counting only money already received.
  Bills and entries from older versions count as paid. The PDF does not change.

THE BOTTOM OF THE BILL
  รวม <category> (one line per category) / Vat / รวมทั้งสิ้น (grand total). Without categories: รวม / Vat / รวมทั้งสิ้น.

SETTINGS  (billing\config.json)
  promptpay_id   receiver of the QR code      bill_prefix   prefix of bill numbers (BRP-2569-11-0001)
  vat_rate       VAT percent                  shop_name     title shown on the page
  Item suggestions can be extended in billing\items_seed.csv  (one "name,price" per line).

USERS + PASSWORD LOCK  (top right of every page)
  Locked (default): without login you can make bills / entries, but only see and edit what you made in
               that browser tab (closing the tab ends it; the data stays saved). A striped orange bar shows this.
  Not locked : everybody sees and edits everything (switch it from the menu under your name).
  Log in with username + password. Starting users: boon and nemo (all permissions).
  Users with "จัดการผู้ใช้" get a "ผู้ใช้" tab to add users, reset passwords and choose permissions.

YOUR DATA  (billing\backup\ inside this folder)   <- this ONE folder is everything the shop has saved
  The program also shows this location at the bottom of every page ("ดูที่เก็บข้อมูลและวิธีกู้คืน"),
  with a "เปิดโฟลเดอร์" button that opens it in Explorer (for everyone, no login needed).
  <licence plate>.pdf    the bills            bill_index.csv / item_index.csv   one row per bill / per item
  ledger.csv             other income/expense users.json / settings.json        users and lock setting
  trash\                 deleted bills        server.log                        problems are logged here
  The trash is emptied automatically: files that have been in it for more than 60 days (about 2 months) are
  deleted for good (checked when the program starts and then once a day; change the number of days with
  "trash_keep_days" in billing\config.json). Nothing else in backup is ever deleted automatically.
  BACK UP: copy the whole backup folder to a USB stick / Google Drive regularly.
  RESTORE (broken PC, moving to a new PC): unzip the program, put your backup folder into its billing\ folder
  (so you have billing\backup), then run install.bat. An existing backup folder is always kept as it is.
  Older versions called this folder "output" - it is renamed to "backup" automatically.

TROUBLESHOOTING
  If the page looks old: run check_version.bat, or run stop.bat and then the shortcut.
  Problems are logged in billing\backup\server.log.
