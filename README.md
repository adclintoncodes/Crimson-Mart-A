**Crimson Mart**

Crimson Mart is an online marketplace for Harvard students. You can buy everyday dorm things and sell what you don't need to other students. Sellers set up a profile with their photo, house and contact details, so buyers always know who sold them an item. It's built with Python, Flask, SQLite and Bootstrap. Payment is simulated, so no real money is involved.

**Video**

Link: https://www.youtube.com/watch?v=wSZiEE3srA8

**Requirements**

Crimson Mart runs in cs50.dev, where everything is already installed. I tested it there with Python 3.15.2 and Flask 3.1.3. Anywhere else, you need Python 3, pip, and the packages in requirements.txt (Flask and cs50). You also need an internet connection and an up-to-date browser.


**Setup**
```
cd CrimsonMart
pip install -r requirements.txt
```

The database, mart.db, already has the tables and sample products, so there's nothing else to set up. Please don't delete it, because the app needs the file to exist.


**Configuration**
There's nothing to configure. The project doesn't use any API keys or environment variables.

**Running**
```
flask run
```
Open the link that appears in the terminal, or open port 5000 from the Ports tab. You should see the Crimson Mart homepage, with Login and Sign Up buttons in the top right.


**Using**
Everything except the homepage needs an account, so start by making one.

1. Sign up. Click "Sign Up", enter your name, email and password, and you're logged in.
2. Browse. On the Catalogue page, you can filter by category, search by name or category, and sort by price or rating.
3. Save favourites. Click the heart on a product, and it turns red and shows up on your Favourites page.
4. Buy. Click "Add to Cart", then click the cart icon to check out. Payment is fake, so any details work, like card number 4242 4242 4242 4242.
5. Track orders. The Orders page lists your orders, numbered from your first one, with the seller's photo, name, house, phone and email under each item.
6. Sell. Click "Sell" and fill in your seller profile first (any 8-digit Harvard ID, a photo, email, phone and house). Then list an item with a name, category, price, quantity and photo. Your Sell page only shows your own listings.
7. Try both sides. List an item with one account, buy it with a second account, and the second account's Orders page will show the seller's details.
8. Finish up. Click the profile icon to change your password, and click "Logout" when you're done.
