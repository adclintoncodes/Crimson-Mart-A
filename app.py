"""
Crimson Mart, a small Flask marketplace for students.

Routes read and write mart.db through the functions in helpers.py.
"""

import os
import re

from flask import (
    Flask,
    Response,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)

from helpers import (
    CATEGORIES,
    HOUSES,
    add_catalogue_item,
    add_to_cart,
    allowed_file,
    cart_count,
    cart_subtotal,
    count_orders,
    favourite_ids,
    get_cart,
    get_catalogue,
    get_catalogue_image,
    get_favourites,
    get_orders,
    get_seller,
    get_seller_listings,
    get_seller_photo,
    harvard_id_taken,
    init_db,
    login_required,
    place_order,
    register_user,
    remove_from_cart,
    save_seller,
    toggle_favourite,
    usd,
    verify_user,
)

# App setup
app = Flask(__name__)
# Signs the session cookie; replace with a real secret in production
app.secret_key = "crimson-mart-dev-key"
# Reject requests larger than 8 MB, which covers photo uploads
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
# Lets templates format prices with the usd filter
app.jinja_env.filters["usd"] = usd

# Create any missing tables and seed the catalogue if it is empty
init_db()


# Template context
@app.context_processor
def inject_cart_count():
    """
    Add values every template needs without each route passing them in:
    cart_count for the cart badge, favourite_ids for the heart icons, and
    current_seller for the navbar profile photo.
    """
    # None when logged out; the helpers return empty values in that case
    user_id = session.get("user_id")
    return {
        "cart_count": cart_count(user_id),
        "favourite_ids": favourite_ids(user_id),
        "current_seller": get_seller(user_id),
    }


# Image routes
@app.route("/images/<path:filename>")
def serve_image(filename):
    """Serve a decorative image file from the images folder on disk."""
    return send_from_directory(os.path.join(app.root_path, "images"), filename)


@app.route("/catalogue/image/<int:item_id>")
def catalogue_image(item_id):
    """Serve a product photo stored as a BLOB in the catalogue table."""
    blob, mime = get_catalogue_image(item_id)
    # No catalogue item with this id
    if blob is None:
        return ("Not found", 404)
    # Content type is detected from the image bytes by the helper
    return Response(blob, mimetype=mime)


# Written with the help of Claude Code (an AI tool).
@app.route("/seller/photo/<int:user_id>")
@login_required
def seller_photo(user_id):
    """Serve a seller's profile photo stored as a BLOB in the sellers table."""
    blob, mime = get_seller_photo(user_id)
    # This user has no seller profile
    if blob is None:
        return ("Not found", 404)
    return Response(blob, mimetype=mime)


# Home and catalogue
@app.route("/")
def homepage():
    """Show the landing page with a few featured catalogue items."""
    # Feature the first four in-stock items
    products = get_catalogue(in_stock_only=True)[:4]
    return render_template("homepage.html", products=products)


@app.route("/catalogue")
@login_required
def catalogue():
    """Show every in-stock item, along with the categories used for filtering."""
    products = get_catalogue(in_stock_only=True)
    return render_template("catalogue.html", products=products, categories=CATEGORIES)


# Cart routes
@app.route("/cart/add/<int:item_id>", methods=["POST"])
@login_required
def cart_add(item_id):
    """Add one of this item to the current user's cart."""
    # The helper checks stock and returns a message for success or failure
    ok, message = add_to_cart(session["user_id"], item_id)
    flash(message, "success" if ok else "danger")
    # Go back to the page the item was added from, or the catalogue if unknown
    return redirect(request.referrer or url_for("catalogue"))


@app.route("/cart/remove/<int:cart_id>", methods=["POST"])
@login_required
def cart_remove(cart_id):
    """Remove one line from the cart and return to checkout."""
    # The delete is limited to this user's rows, so other carts cannot be touched
    remove_from_cart(session["user_id"], cart_id)
    flash("Item removed from cart.", "info")
    return redirect(url_for("checkout"))


# Favourites
# Both favourites routes were written with the help of Claude Code (an AI tool).
@app.route("/favourites")
@login_required
def favourites():
    """Show every item the current user has added to their favourites."""
    products = get_favourites(session["user_id"])
    return render_template("favourites.html", products=products)


@app.route("/favourites/toggle/<int:item_id>", methods=["POST"])
@login_required
def favourite_toggle(item_id):
    """
    Add the item to the user's favourites, or remove it if already there.

    Requests made with fetch() ask for JSON so the heart icon can update
    without a page reload. A regular form submission gets a flash message
    and a redirect instead.
    """
    favourited, name = toggle_favourite(session["user_id"], item_id)
    # True when the client's Accept header prefers JSON (the fetch() case)
    wants_json = request.accept_mimetypes.best == "application/json"

    # The helper returns None when the item does not exist
    if favourited is None:
        if wants_json:
            return jsonify(error="Item not found."), 404
        flash("Item not found.", "danger")
        return redirect(request.referrer or url_for("catalogue"))

    # Tell the page the new state so it can fill or clear the heart
    if wants_json:
        return jsonify(item_id=item_id, favourited=favourited)

    if favourited:
        flash(f'Added “{name}” to your favourites.', "success")
    else:
        flash(f'Removed “{name}” from your favourites.', "info")
    return redirect(request.referrer or url_for("favourites"))


# Checkout
@app.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    """
    Show the cart with the payment form, or place the order.

    GET shows the cart, totals and payment form. POST checks the card
    fields, then places the order, which reduces stock and empties the cart.
    """
    user_id = session["user_id"]
    items = get_cart(user_id)
    # Flat shipping fee; place_order charges the same amount
    shipping = 5.99
    subtotal = cart_subtotal(user_id)
    # Show a zero total rather than shipping alone when the cart is empty
    total = subtotal + shipping if items else 0

    # Payment form submitted
    if request.method == "POST":
        if not items:
            flash("Your cart is empty.", "warning")
            return redirect(url_for("catalogue"))

        # Only checks that the card fields are filled in; no real payment is taken
        card_name = (request.form.get("card_name") or "").strip()
        card_number = (request.form.get("card_number") or "").strip()
        if not card_name or not card_number:
            flash("Please enter your card details.", "danger")
            return redirect(url_for("checkout"))

        # On failure (for example, not enough stock) result is the error message
        ok, result = place_order(user_id)
        if not ok:
            flash(result, "danger")
            return redirect(url_for("checkout"))

        # Order numbers are counted per user, so the new order's number is
        # the user's total order count rather than the database id
        flash(f"Payment successful! Order #{count_orders(user_id)} is being processed.", "success")
        return redirect(url_for("orders"))

    return render_template(
        "checkout.html",
        items=items,
        shipping=shipping,
        subtotal=subtotal,
        total=total,
    )


# Orders
@app.route("/orders")
@login_required
def orders():
    """
    Show the items still waiting in the cart and the user's paid orders,
    newest first.
    """
    user_id = session["user_id"]
    cart_items = get_cart(user_id)
    paid_orders = get_orders(user_id)
    return render_template(
        "orders.html",
        cart_items=cart_items,
        orders=paid_orders,
    )


# Selling
@app.route("/sell", methods=["GET", "POST"])
@login_required
def sell():
    """
    List a new item for sale.

    GET shows the listing form and the seller's current listings. POST
    validates the form and saves the item, with its photo, to the catalogue.
    """
    user_id = session["user_id"]

    # The seller profile and category checks in this route were written with the help of Claude Code (an AI tool).
    # A seller profile is required so buyers know who they are buying from
    if get_seller(user_id) is None:
        flash("Set up your seller profile before listing an item.", "info")
        return redirect(url_for("seller_profile"))

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        price = request.form.get("price")
        quantity = request.form.get("quantity")
        rating = request.form.get("rating", "5")
        category = request.form.get("category")
        photo = request.files.get("photo")

        # Name, price, quantity and a photo are all required
        if not name or not price or not quantity or not photo or not photo.filename:
            flash("Please fill in all fields and choose a photo.", "danger")
            return redirect(url_for("sell"))

        # Only accept one of the known categories
        if category not in CATEGORIES:
            flash("Please choose a category.", "danger")
            return redirect(url_for("sell"))

        # Check the file extension against the allowed image types
        if not allowed_file(photo.filename):
            flash("Invalid image type. Use PNG, JPG, WEBP, GIF, or AVIF.", "danger")
            return redirect(url_for("sell"))

        # Save the listing with the photo bytes stored in the database.
        # The helper converts price, quantity and rating to numbers and
        # raises if any of them is not a valid number.
        try:
            add_catalogue_item(
                name=name,
                image_blob=photo.read(),
                quantity=quantity,
                rating=rating,
                price=price,
                category=category,
                seller_id=user_id,
            )
        except (TypeError, ValueError):
            flash("Price, quantity, and rating must be valid numbers.", "danger")
            return redirect(url_for("sell"))

        flash(f'“{name}” is now listed in the catalogue!', "success")
        return redirect(url_for("catalogue"))

    # Show only this seller's listings, including sold-out ones
    return render_template(
        "sell.html",
        listings=get_seller_listings(user_id),
        categories=CATEGORIES,
    )


# Written with the help of Claude Code (an AI tool).
@app.route("/seller_profile", methods=["GET", "POST"])
@login_required
def seller_profile():
    """
    Create or edit the current user's seller profile.

    GET shows the form, pre-filled if a profile already exists. POST
    validates and saves the profile, then continues to the Sell page.
    """
    user_id = session["user_id"]
    # None if this user has not set up a profile yet
    seller = get_seller(user_id)

    if request.method == "POST":
        # Keys match save_seller's arguments, and the dict also refills the form on errors
        form = {
            "harvard_id": (request.form.get("harvard_id") or "").strip(),
            "email": (request.form.get("email") or "").strip().lower(),
            "phone": (request.form.get("phone") or "").strip(),
            "house": request.form.get("house") or "",
        }
        photo = request.files.get("photo")
        # None means no new photo, which keeps the existing one when editing
        photo_blob = photo.read() if photo and photo.filename else None

        # Check each field in order and stop at the first problem
        error = None
        if not re.fullmatch(r"\d{8}", form["harvard_id"]):
            error = "Your Harvard ID must be exactly 8 digits."
        elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", form["email"]):
            error = "Please enter a valid email address."
        # Allow spaces, dots, dashes and brackets, but require at least 7 digits
        elif (not re.fullmatch(r"\+?[\d\s().-]{7,20}", form["phone"])
              or sum(ch.isdigit() for ch in form["phone"]) < 7):
            error = "Please enter a valid phone number."
        elif form["house"] not in HOUSES:
            error = "Please choose your Harvard house."
        # A photo is only required when creating a new profile
        elif photo_blob is None and seller is None:
            error = "Please upload a photo of yourself."
        elif photo_blob is not None and (not allowed_file(photo.filename) or not photo_blob):
            error = "Invalid photo. Use PNG, JPG, WEBP, GIF, or AVIF."
        # Each Harvard ID can belong to only one seller
        elif harvard_id_taken(form["harvard_id"], user_id):
            error = "That Harvard ID is already linked to another seller."

        # Render instead of redirecting so the user's input stays in the form
        if error:
            flash(error, "danger")
            return render_template("seller_profile.html", form=form, houses=HOUSES)

        # Inserts a new profile or updates the existing one
        save_seller(user_id, photo_blob=photo_blob, **form)
        flash("Seller profile saved.", "success")
        return redirect(url_for("sell"))

    # Pre-fill with the saved profile, or start with an empty form
    return render_template("seller_profile.html", form=seller or {}, houses=HOUSES)


# Authentication
@app.route("/signin", methods=["GET", "POST"])
def signin():
    """Log in an existing user."""
    # Skip the sign-in page for users who are already logged in
    if session.get("user_id"):
        return redirect(url_for("homepage"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        if not email or not password:
            flash("Email and password are required.", "danger")
            return render_template("signin.html")

        # None for an unknown email or a wrong password; the message does not say which
        user = verify_user(email, password)
        if user is None:
            flash("Invalid email or password.", "danger")
            return render_template("signin.html")

        # Store the user in the session to log them in
        session["user_id"] = user["id"]
        session["user_name"] = user["name"]
        flash("Welcome back!", "success")
        return redirect(url_for("homepage"))

    return render_template("signin.html")


@app.route("/create_account", methods=["GET", "POST"])
def create_account():
    """Register a new user account."""
    # Logged-in users do not need to register
    if session.get("user_id"):
        return redirect(url_for("homepage"))

    if request.method == "POST":
        name = (request.form.get("fullname") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirmation = request.form.get("confirmation") or ""

        # All fields are required and the passwords must match
        if not name or not email or not password:
            flash("Please fill in all fields.", "danger")
            return render_template("create_account.html")
        if password != confirmation:
            flash("Passwords do not match.", "danger")
            return render_template("create_account.html")

        # Hashes the password; returns None if the email is already registered
        user_id = register_user(name, email, password)
        if user_id is None:
            flash("That email is already registered.", "danger")
            return render_template("create_account.html")

        # Log the new user in straight away
        session["user_id"] = user_id
        session["user_name"] = name
        flash("welcome to Crimson Mart!", "success")
        return redirect(url_for("homepage"))

    return render_template("create_account.html")


@app.route("/changepassword", methods=["GET", "POST"])
@login_required
def changepassword():
    """Change the logged-in user's password."""
    if request.method == "POST":
        # This route queries the users table directly rather than through a helper
        from helpers import db
        from werkzeug.security import check_password_hash, generate_password_hash

        current = request.form.get("current") or ""
        new_password = request.form.get("new_password") or ""
        confirmation = request.form.get("confirmation") or ""

        rows = db.execute("SELECT * FROM users WHERE id = ?", session["user_id"])
        user = rows[0]

        # The current password must be correct before anything changes
        if not check_password_hash(user["hashed_password"], current):
            flash("Current password is incorrect.", "danger")
            return render_template("changepassword.html")
        if not new_password or new_password != confirmation:
            flash("New passwords must match and not be empty.", "danger")
            return render_template("changepassword.html")

        # Store only the hash of the new password
        db.execute(
            "UPDATE users SET hashed_password = ? WHERE id = ?",
            generate_password_hash(new_password),
            session["user_id"],
        )
        flash("Password updated successfully.", "success")
        return redirect(url_for("homepage"))

    return render_template("changepassword.html")


@app.route("/logout")
def logout():
    """Log the user out and return to the home page."""
    # Clear before flashing, since flash messages are stored in the session too
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("homepage"))


# Start the development server when run directly
if __name__ == "__main__":
    app.run(debug=True)
