**Crimson Mart: Design**

**Overview**

Crimson Mart is a Flask app with one SQLite database, mart.db.

- app.py has all the routes. Each route checks the input, calls a helper, then shows a page or redirects with a flash message.
- helpers.py has the database code: creating the tables, adding the starter products, and functions for users, the catalogue, the cart, favourites, sellers and orders.
- mart.db has seven tables: users, catalogue, cart, orders, order_items, favourites and sellers.
- templates/ has the pages. They all extend layout.html, and shared pieces like the product card live in templates/includes.
- static/ has styles.css and favourites.js, which makes the hearts work without reloading the page.

Most routes use login_required. A context processor gives every page the cart count, the user's favourites and their seller profile, so the navbar is always up to date.

**Key design decisions**

The first two decisions are from the version I built before I started using Claude Code. The other three came with features I built with Claude Code.

1. Photos are stored in the database as BLOBs instead of as files in a folder. Everything about an item stays in one row and file names can't clash, but mart.db gets bigger. Since the database doesn't record the file type, mime_from_blob in helpers.py works it out from the first few bytes.

2. Orders keep their own copy of each item's name and price in order_items instead of looking them up in catalogue later. It repeats some data, but an old order always shows what the buyer actually paid, even if the seller changes the listing. place_order also checks stock again before saving, in case someone else bought the item first.

3. Seller details live in their own sellers table instead of in extra columns on users. Most users only buy, so this avoids a lot of empty columns and lets every seller field be required. The cost is an extra table and a few joins. The sell route sends anyone without a profile to the seller profile page first.

4. The catalogue filters, search and sort run in the browser instead of on the server. Results update instantly without reloading, which suits a small student catalogue, but it wouldn't scale well to thousands of items.

5. Each heart is a normal form, and favourites.js sends it with fetch. The route returns JSON for fetch and a redirect otherwise, so the hearts still work without JavaScript. A UNIQUE (user_id, item_id) constraint stops a double click from saving an item twice.


**A challenge I overcame**

A new account's first order showed up as something like "Order #8" instead of "Order #1". I noticed the number matched the total number of orders on the whole site, so the page was showing orders.id, which every user shares. My first idea was to SUM the user's items, but that counts items, not orders. The fix, was to count the user's own orders up to and including each one inside get_orders. That way every user's orders are numbered 1, 2, 3, and the numbers never change.


**Looking back**

If I started over, I'd plan the database for sellers and categories from the start, wrap place_order in a transaction, and add CSRF protection to the forms. With more time, I'd let sellers edit their listings and update order status, and I'd add buyer reviews, messaging between buyers and sellers, and HarvardKey sign-in.


**AI disclosure**

I used Claude Code, Anthropic's AI coding assistant, in VS Code on cs50.dev, starting on December 4, 2026. By then I had already built the first version of Crimson Mart: accounts, the catalogue, the cart, checkout, orders, the Sell form, the database and the overall look of the site. My first prompt was to get the favourite hearts working. After that, I used it to build features from my descriptions, fix bugs I found, restyle backgrounds to match mockups I gave it.

Three examples:

1. Favourites. I asked for the heart to turn red and the item to show up on the Favourites page. It built this on top of my existing favourites table and heart button, and I kept it as it was.
2. Backgrounds. I asked for the homepage and account pages to match pictures I attached. I rejected the first tint because it was too deep a red, and it took several rounds of my feedback to get it right.

3. These parts were mostly written by Claude Code from my descriptions, and they're marked with comments in the code:

- Making favourites work (favourite_toggle, toggle_favourite, favourites.js and the Favourites page).
- Making the catalogue filters, search and sort work.
- Seller profiles (the sellers table, the seller_profile route and page, and the seller details on the Orders page).
- The database upgrade code in init_db and the per-user order numbers.
- The CSS for these features and the reworked backgrounds.
