"""
Database and utility helpers for Crimson Mart.

Covers schema setup, the catalogue, user accounts, the cart, seller
profiles, favourites and orders.
"""

import os
import time
from functools import wraps

from cs50 import SQL
from flask import redirect, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

# Single database connection shared by the whole app
db = SQL("sqlite:///mart.db")

# Image file extensions accepted for listing uploads
ALLOWED_EXT = {"png", "jpg", "jpeg", "gif", "webp", "avif"}

# Folder holding the bundled product photos used to seed the catalogue
IMAGES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images")

# Categories used by the catalogue filters and the Sell form
CATEGORIES = ["Electronics", "Fashion", "Home & Living", "Accessories", "Books", "Other"]

# Harvard undergraduate houses offered on the seller profile form
HOUSES = [
    "Adams", "Cabot", "Currier", "Dunster", "Eliot", "Kirkland",
    "Leverett", "Lowell", "Mather", "Pforzheimer", "Quincy", "Winthrop",
]

# Starter products inserted into an empty catalogue. Other images in
# IMAGES_DIR, such as screenshots and backgrounds, are not products.
SEED_ITEMS = [
    {"file": "Crimson Harvard Collegiate Hoodie.png", "name": "Harvard Hoodie", "price": 59.99, "rating": 5, "category": "Fashion"},
    {"file": "kettle.avif", "name": "Electric Kettle", "price": 34.99, "rating": 4, "category": "Home & Living"},
    {"file": "iron.jpg", "name": "Steam Iron", "price": 39.99, "rating": 4, "category": "Home & Living"},
    {"file": "pillow.webp", "name": "Throw Pillow", "price": 19.99, "rating": 5, "category": "Home & Living"},
    {"file": "lampstand.jpg", "name": "Lamp Stand", "price": 44.99, "rating": 4, "category": "Home & Living"},
    {"file": "football.jpg", "name": "Football", "price": 24.99, "rating": 5, "category": "Other"},
    {"file": "shoe_rack.avif", "name": "Shoe Rack", "price": 49.99, "rating": 4, "category": "Home & Living"},
    {"file": "image.png", "name": "Mini Speaker", "price": 29.99, "rating": 4, "category": "Electronics"},
]

# SELLER_COLUMNS and SELLER_JOINS were written with the help of Claude Code (an AI tool).
# Seller details selected alongside cart and order lines. seller_photo_v is
# the profile's updated_at, used as a version on the photo URL.
SELLER_COLUMNS = """
    catalogue.seller_id,
    users.name AS seller_name,
    sellers.phone AS seller_phone,
    sellers.email AS seller_email,
    sellers.house AS seller_house,
    sellers.updated_at AS seller_photo_v
"""
# Joins that supply SELLER_COLUMNS. They are LEFT JOINs so items stocked by
# Crimson Mart itself (seller_id is NULL) are still returned.
SELLER_JOINS = """
    LEFT JOIN users ON users.id = catalogue.seller_id
    LEFT JOIN sellers ON sellers.user_id = catalogue.seller_id
"""


# Route and template helpers
def login_required(f):
    """Decorate a route so it redirects to the sign-in page when nobody is logged in."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # No user in the session, so send the visitor to sign in
        if session.get("user_id") is None:
            return redirect(url_for("signin"))
        return f(*args, **kwargs)
    return decorated_function


def usd(value):
    """Format a number as US dollars, for example 12.5 becomes $12.50."""
    try:
        return f"${float(value):,.2f}"
    except (TypeError, ValueError):
        # None or non-numeric input
        return "$0.00"


# Schema and seed data
def init_db():
    """Create missing tables, upgrade older databases and seed the catalogue."""

    # Products for sale. seller_id is NULL for items stocked by Crimson Mart itself
    db.execute("""
        CREATE TABLE IF NOT EXISTS catalogue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            image BLOB NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1,
            rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
            price REAL NOT NULL,
            category TEXT NOT NULL DEFAULT 'Other',
            seller_id INTEGER,
            FOREIGN KEY (seller_id) REFERENCES users(id)
        )
    """)

    # The upgrade steps and the sellers table below were written with the help of Claude Code (an AI tool).
    # Databases created before seller listings and categories lack these columns
    add_column_if_missing("catalogue", "seller_id", "INTEGER REFERENCES users(id)")
    if add_column_if_missing("catalogue", "category", "TEXT NOT NULL DEFAULT 'Other'"):
        # Existing rows all defaulted to 'Other', so restore the seed items' categories
        for item in SEED_ITEMS:
            db.execute(
                "UPDATE catalogue SET category = ? WHERE name = ? AND seller_id IS NULL",
                item["category"], item["name"],
            )

    # Seller profiles, one per user, shown to buyers with their cart and orders
    db.execute("""
        CREATE TABLE IF NOT EXISTS sellers (
            user_id INTEGER PRIMARY KEY,
            harvard_id TEXT NOT NULL UNIQUE,
            photo BLOB NOT NULL,
            email TEXT NOT NULL,
            phone TEXT NOT NULL,
            house TEXT NOT NULL,
            updated_at INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # Written with the help of Claude Code (an AI tool).
    # Older databases have a favourites table without a user_id column. Those
    # rows cannot be linked to a shopper, so drop the table and recreate it below.
    # pragma_table_info returns no rows if the table does not exist yet.
    columns = db.execute("SELECT name FROM pragma_table_info('favourites')")
    if columns and "user_id" not in {c["name"] for c in columns}:
        db.execute("DROP TABLE favourites")

    # Hearted items, one row per user and item
    db.execute("""
        CREATE TABLE IF NOT EXISTS favourites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            item_id INTEGER NOT NULL,
            item_name TEXT NOT NULL,
            UNIQUE (user_id, item_id),
            FOREIGN KEY (item_id) REFERENCES catalogue(id),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # Registered users
    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            hashed_password TEXT NOT NULL
        )
    """)

    # Cart lines. add_to_cart keeps a single row per user and item
    db.execute("""
        CREATE TABLE IF NOT EXISTS cart (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            item_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (item_id) REFERENCES catalogue(id)
        )
    """)

    # One row per placed order
    db.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Processing',
            total REAL NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # Items in each order. Name and price are copied at checkout so the order
    # history stays the same if the listing changes later.
    db.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            item_id INTEGER,
            item_name TEXT NOT NULL,
            price REAL NOT NULL,
            quantity INTEGER NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id)
        )
    """)

    # Fill an empty catalogue with the starter products
    seed_catalogue()


def seed_catalogue():
    """Insert the SEED_ITEMS products, 5 units each, but only into an empty catalogue."""
    # Leave the catalogue alone once it has any rows, so seeding never duplicates
    existing = db.execute("SELECT COUNT(*) AS n FROM catalogue")
    if existing[0]["n"] > 0:
        return

    for item in SEED_ITEMS:
        path = os.path.join(IMAGES_DIR, item["file"])
        # Skip products whose image file is missing
        if not os.path.isfile(path):
            continue
        # Images are stored in the database as raw bytes
        with open(path, "rb") as f:
            blob = f.read()
        db.execute(
            """INSERT INTO catalogue (name, image, quantity, rating, price, category)
               VALUES (?, ?, ?, ?, ?, ?)""",
            item["name"], blob, 5, item["rating"], item["price"], item["category"],
        )


# Written with the help of Claude Code (an AI tool).
def add_column_if_missing(table, column, definition):
    """Add a column to a table unless it already exists. Return True if it was added."""
    # Table and column names cannot be bound as parameters, so they are formatted
    # into the SQL. Only call this with names from the code, never user input.
    columns = db.execute(f"SELECT name FROM pragma_table_info('{table}')")
    if column in {c["name"] for c in columns}:
        return False
    db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    return True


# File and image utilities
def allowed_file(filename):
    """Return True if the filename ends in one of the ALLOWED_EXT extensions."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXT


def mime_from_blob(blob):
    """Guess an image's Content-Type from the signature bytes at the start of the data."""
    if not blob:
        return "application/octet-stream"
    if blob[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if blob[:2] == b"\xff\xd8":
        return "image/jpeg"
    # WebP is a RIFF container with a WEBP form type
    if blob[:4] == b"RIFF" and blob[8:12] == b"WEBP":
        return "image/webp"
    if blob[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    # AVIF starts with an ftyp box whose brand is avif or avis
    if blob[4:12] in (b"ftypavif", b"ftypavis"):
        return "image/avif"
    return "application/octet-stream"


# Catalogue helpers
def get_catalogue(in_stock_only=True):
    """Return catalogue items, without image data, as a list of dicts."""
    if in_stock_only:
        # Shop view: only items that can still be bought, oldest first
        return db.execute(
            "SELECT id, name, quantity, rating, price, category FROM catalogue WHERE quantity > 0 ORDER BY id"
        )
    # Every item, including sold-out ones, newest first
    return db.execute(
        "SELECT id, name, quantity, rating, price, category FROM catalogue ORDER BY id DESC"
    )


# Written with the help of Claude Code (an AI tool).
def get_seller_listings(user_id):
    """Return every item the user has listed, including sold-out ones, newest first."""
    return db.execute(
        """SELECT id, name, quantity, rating, price, category
           FROM catalogue WHERE seller_id = ? ORDER BY id DESC""",
        user_id,
    )


def get_catalogue_image(item_id):
    """Return (blob, mime_type) for an item's image, or (None, None) if the item is not found."""
    rows = db.execute("SELECT image FROM catalogue WHERE id = ?", item_id)
    if not rows:
        return None, None
    blob = rows[0]["image"]
    return blob, mime_from_blob(blob)


def add_catalogue_item(name, image_blob, quantity, rating, price, category, seller_id):
    """Insert a new listing owned by seller_id and return its id."""
    # db.execute returns the new row's id for an INSERT
    return db.execute(
        """INSERT INTO catalogue (name, image, quantity, rating, price, category, seller_id)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        name, image_blob, int(quantity), int(rating), float(price), category, seller_id,
    )


def get_item(item_id):
    """Return one catalogue item without its image, or None if it does not exist."""
    rows = db.execute(
        "SELECT id, name, quantity, rating, price FROM catalogue WHERE id = ?",
        item_id,
    )
    return rows[0] if rows else None


# User accounts
def register_user(name, email, password):
    """
    Create a user with a hashed password.
    Return the new user id, or None if the email is already registered.
    """
    # Each email can only be registered once
    taken = db.execute("SELECT id FROM users WHERE email = ?", email)
    if taken:
        return None
    # Store only the password hash, never the password itself
    hashed = generate_password_hash(password)
    return db.execute(
        "INSERT INTO users (name, email, hashed_password) VALUES (?, ?, ?)",
        name, email, hashed,
    )


def verify_user(email, password):
    """Return the user row if the email and password match, otherwise None."""
    rows = db.execute("SELECT * FROM users WHERE email = ?", email)
    if not rows:
        return None
    user = rows[0]
    if not check_password_hash(user["hashed_password"], password):
        return None
    return user


# Cart helpers
def cart_count(user_id):
    """Return the total number of units in the user's cart, shown on the cart badge."""
    # Logged-out visitors have an empty cart
    if not user_id:
        return 0
    # COALESCE turns the NULL sum of an empty cart into 0
    rows = db.execute(
        "SELECT COALESCE(SUM(quantity), 0) AS n FROM cart WHERE user_id = ?",
        user_id,
    )
    return int(rows[0]["n"])


def get_cart(user_id):
    """
    Return the user's cart lines with item name, price, quantity, line total
    and seller details. Images are served separately by /catalogue/image/<id>.
    """
    return db.execute(
        f"""
        SELECT cart.id AS cart_id,
               cart.item_id,
               cart.quantity AS qty,
               catalogue.name,
               catalogue.price,
               (cart.quantity * catalogue.price) AS line_total,
               {SELLER_COLUMNS}
        FROM cart
        JOIN catalogue ON catalogue.id = cart.item_id
        {SELLER_JOINS}
        WHERE cart.user_id = ?
        ORDER BY cart.id
        """,
        user_id,
    )


def add_to_cart(user_id, item_id):
    """
    Add one unit of an item to the user's cart without exceeding the stock.
    Return (ok, message).
    """
    # Refuse unknown or sold-out items
    item = get_item(item_id)
    if item is None:
        return False, "Item not found."
    if item["quantity"] < 1:
        return False, "Sorry, that item is out of stock."

    # Increase the existing cart line if there is one, otherwise add a new line
    existing = db.execute(
        "SELECT id, quantity FROM cart WHERE user_id = ? AND item_id = ?",
        user_id, item_id,
    )
    if existing:
        new_qty = existing[0]["quantity"] + 1
        # The cart cannot hold more units than are in stock
        if new_qty > item["quantity"]:
            return False, "No more stock available for this item."
        db.execute(
            "UPDATE cart SET quantity = ? WHERE id = ?",
            new_qty, existing[0]["id"],
        )
    else:
        db.execute(
            "INSERT INTO cart (user_id, item_id, quantity) VALUES (?, ?, 1)",
            user_id, item_id,
        )
    return True, f'Added “{item["name"]}” to your cart.'


def remove_from_cart(user_id, cart_id):
    """Delete a cart line, but only if it belongs to this user."""
    db.execute(
        "DELETE FROM cart WHERE id = ? AND user_id = ?",
        cart_id, user_id,
    )


def cart_subtotal(user_id):
    """Return the cart total before shipping, the sum of quantity times price."""
    # COALESCE gives 0 for an empty cart
    rows = db.execute(
        """
        SELECT COALESCE(SUM(cart.quantity * catalogue.price), 0) AS subtotal
        FROM cart
        JOIN catalogue ON catalogue.id = cart.item_id
        WHERE cart.user_id = ?
        """,
        user_id,
    )
    return float(rows[0]["subtotal"])


# Seller profile helpers
# The seller profile helpers were written with the help of Claude Code (an AI tool).
def get_seller(user_id):
    """Return the user's seller profile without the photo, or None if they have not set one up."""
    if not user_id:
        return None
    rows = db.execute(
        """SELECT user_id, harvard_id, email, phone, house, updated_at
           FROM sellers WHERE user_id = ?""",
        user_id,
    )
    return rows[0] if rows else None


def get_seller_photo(user_id):
    """Return (blob, mime_type) for a seller's profile photo, or (None, None)."""
    rows = db.execute("SELECT photo FROM sellers WHERE user_id = ?", user_id)
    if not rows:
        return None, None
    blob = rows[0]["photo"]
    return blob, mime_from_blob(blob)


def harvard_id_taken(harvard_id, user_id):
    """Return True if a different user's seller profile already uses this Harvard ID."""
    # Exclude the current user so they can re-save their own profile
    rows = db.execute(
        "SELECT 1 FROM sellers WHERE harvard_id = ? AND user_id != ?",
        harvard_id, user_id,
    )
    return bool(rows)


def save_seller(user_id, harvard_id, email, phone, house, photo_blob=None):
    """
    Create or update the user's seller profile.
    Passing photo_blob=None keeps the existing photo, so it only works for an
    update; a new profile needs a photo.
    """
    now = int(time.time())  # also changes the photo URL so browsers fetch the new image
    if get_seller(user_id) is None:
        # First save: create the profile
        db.execute(
            """INSERT INTO sellers (user_id, harvard_id, photo, email, phone, house, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            user_id, harvard_id, photo_blob, email, phone, house, now,
        )
    elif photo_blob is None:
        # No new photo uploaded: update the details and keep the current photo
        db.execute(
            """UPDATE sellers SET harvard_id = ?, email = ?, phone = ?, house = ?, updated_at = ?
               WHERE user_id = ?""",
            harvard_id, email, phone, house, now, user_id,
        )
    else:
        # New photo uploaded: replace it along with the other details
        db.execute(
            """UPDATE sellers SET harvard_id = ?, photo = ?, email = ?, phone = ?, house = ?, updated_at = ?
               WHERE user_id = ?""",
            harvard_id, photo_blob, email, phone, house, now, user_id,
        )


# Favourites helpers
# The favourites helpers were written with the help of Claude Code (an AI tool).
def favourite_ids(user_id):
    """Return the set of item ids the user has hearted, used to fill in heart icons."""
    # Logged-out visitors have no favourites
    if not user_id:
        return set()
    rows = db.execute("SELECT item_id FROM favourites WHERE user_id = ?", user_id)
    return {row["item_id"] for row in rows}


def get_favourites(user_id):
    """Return the user's hearted catalogue items, most recently hearted first."""
    return db.execute(
        """
        SELECT catalogue.id, catalogue.name, catalogue.quantity,
               catalogue.rating, catalogue.price
        FROM favourites
        JOIN catalogue ON catalogue.id = favourites.item_id
        WHERE favourites.user_id = ?
        ORDER BY favourites.id DESC
        """,
        user_id,
    )


def toggle_favourite(user_id, item_id):
    """
    Heart the item if it is not a favourite yet, otherwise remove the heart.
    Return (favourited, item_name); both are None if the item does not exist.
    """
    item = get_item(item_id)
    if item is None:
        return None, None

    # Try removing it first. db.execute returns the number of deleted rows,
    # so a non-zero result means the item was already a favourite.
    removed = db.execute(
        "DELETE FROM favourites WHERE user_id = ? AND item_id = ?",
        user_id, item_id,
    )
    if removed:
        return False, item["name"]

    # OR IGNORE works with UNIQUE (user_id, item_id) so a quick double click
    # cannot insert a duplicate row
    db.execute(
        "INSERT OR IGNORE INTO favourites (user_id, item_id, item_name) VALUES (?, ?, ?)",
        user_id, item_id, item["name"],
    )
    return True, item["name"]


# Checkout and order history
def place_order(user_id):
    """
    Turn the user's cart into an order.

    Checks stock, creates the orders row, copies each cart line into
    order_items, reduces catalogue stock and empties the cart.
    Return (True, order_id) on success or (False, error_message).
    """
    from datetime import datetime

    items = get_cart(user_id)
    if not items:
        return False, "Your cart is empty."

    # Stock may have changed since the items were added, so check every line
    # before creating anything
    for line in items:
        stock = get_item(line["item_id"])
        if stock is None or stock["quantity"] < line["qty"]:
            return False, f'Not enough stock for “{line["name"]}”.'

    # Flat shipping fee added to every order
    shipping = 5.99
    total = cart_subtotal(user_id) + shipping
    created = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Create the order record; db.execute returns its new id
    order_id = db.execute(
        """INSERT INTO orders (user_id, status, total, created_at)
           VALUES (?, ?, ?, ?)""",
        user_id, "Processing", total, created,
    )

    # Copy each line into the order at its current name and price, then take
    # those units out of stock
    for line in items:
        db.execute(
            """INSERT INTO order_items (order_id, item_id, item_name, price, quantity)
               VALUES (?, ?, ?, ?, ?)""",
            order_id, line["item_id"], line["name"], line["price"], line["qty"],
        )
        db.execute(
            "UPDATE catalogue SET quantity = quantity - ? WHERE id = ?",
            line["qty"], line["item_id"],
        )

    # The order is placed, so clear the cart
    db.execute("DELETE FROM cart WHERE user_id = ?", user_id)
    return True, order_id


# Written with the help of Claude Code (an AI tool).
def count_orders(user_id):
    """Return how many orders the user has placed."""
    rows = db.execute("SELECT COUNT(*) AS n FROM orders WHERE user_id = ?", user_id)
    return rows[0]["n"]


def get_orders(user_id):
    """
    Return the user's orders, newest first, each with a 'products' list of
    its items and seller details for the Orders page.
    """
    # The per-user order number was written with the help of Claude Code (an AI tool).
    # number counts this user's orders up to and including this one, so each
    # user's first order is number 1 whatever its global orders.id is
    headers = db.execute(
        """SELECT id, status, total, created_at,
                  (SELECT COUNT(*) FROM orders AS earlier
                   WHERE earlier.user_id = orders.user_id
                     AND earlier.id <= orders.id) AS number
           FROM orders WHERE user_id = ? ORDER BY id DESC""",
        user_id,
    )
    result = []
    for order in headers:
        # LEFT JOIN on catalogue keeps order items whose listing no longer exists
        products = db.execute(
            f"""SELECT order_items.item_id,
                       order_items.item_name AS name,
                       order_items.price,
                       order_items.quantity AS qty,
                       {SELLER_COLUMNS}
                FROM order_items
                LEFT JOIN catalogue ON catalogue.id = order_items.item_id
                {SELLER_JOINS}
                WHERE order_items.order_id = ?""",
            order["id"],
        )
        result.append({
            "id": order["id"],
            "number": order["number"],
            "status": order["status"],
            "total": order["total"],
            "date": order["created_at"],
            "products": products,
        })
    return result
