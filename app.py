from flask import Flask, request, jsonify, render_template, session
from config import get_connection
import webbrowser
import threading
import queue
import pyttsx3
import time
import verifier
from werkzeug.security import generate_password_hash, check_password_hash

# ============================
# 🔥 ADDED FOR PAYMENT QR
# ============================
import qrcode
import io
import base64

app = Flask(__name__)
app.secret_key = "abc123"

# =========================================================
# SPEECH SYSTEM (Re-initialized per scan to prevent hanging)
# =========================================================

speech_queue = queue.Queue()

def speech_worker():
    """
    This worker handles the voice. To prevent it from stopping after one scan,
    we create a fresh engine instance for every message and then delete it.
    """
    while True:
        text = speech_queue.get()
        if text is None:
            break

        try:
            engine = pyttsx3.init()
            engine.setProperty('rate', 165)
            engine.setProperty('volume', 1.0)
            engine.say(text)
            engine.runAndWait()
            engine.stop()
            del engine
        except Exception as e:
            print(f"Speech error: {e}")

        speech_queue.task_done()
        time.sleep(0.1)

threading.Thread(target=speech_worker, daemon=True).start()

print("Flask/Speech System ready...")

# =========================================================
# ROUTES
# =========================================================

@app.route("/")
def index():
    return render_template("login.html")

@app.route("/scanner")
def scanner_page():
    return render_template("scanner.html")

@app.route("/cart")
def cart_page():
    cart = session.get("cart", [])
    total = sum(item["subtotal"] for item in cart)
    return render_template("cart.html", cart=cart, total=total)

# =========================================================
# AUTHENTICATION
# =========================================================

@app.route("/login", methods=["POST"])
def login():
    data = request.get_json()
    username = data.get("username")
    password = data.get("password")

    con = get_connection()
    cur = con.cursor(dictionary=True)
    cur.execute("SELECT * FROM users WHERE username=%s", (username,))
    user = cur.fetchone()
    cur.close()
    con.close()

    if not user or not check_password_hash(user["password"], password):
        return jsonify({"status": "error", "message": "Invalid credentials"})

    session["user"] = username
    return jsonify({"status": "ok"})

@app.route("/signup", methods=["POST"])
def signup():
    data = request.get_json()
    username = data.get("username")
    password = data.get("password")
    hashed = generate_password_hash(password)

    con = get_connection()
    cur = con.cursor()
    try:
        cur.execute(
            "INSERT INTO users (username, password) VALUES (%s, %s)",
            (username, hashed)
        )
        con.commit()
        return jsonify({"status": "ok"})
    except:
        return jsonify({"status": "error", "message": "Username taken"})
    finally:
        cur.close()
        con.close()

# =========================================================
# BARCODE SCAN
# =========================================================

@app.route("/scan", methods=["POST"])
def scan_barcode():
    data = request.get_json()
    barcode = str(data.get("barcode", "")).strip()

    if not barcode:
        return jsonify({"status": "error", "message": "No barcode received"})

    con = get_connection()
    cur = con.cursor(dictionary=True)

    product = None
    try:
        cur.execute(
            "SELECT name, expiry_date, price FROM products WHERE barcode=%s",
            (barcode,)
        )
        product = cur.fetchone()

        if not product:
            cur.execute(
                "SELECT name, weight, price FROM drypro WHERE barcode=%s",
                (barcode,)
            )
            product = cur.fetchone()
    finally:
        cur.close()
        con.close()

    if not product:
        text = "Product not found"
        print(f"FAILED SCAN: [{barcode}]")
        speech_queue.put(text)
        return jsonify({"status": "error", "text": text})

    name = product["name"]
    price = product["price"]
    session["scanned_product"] = name
    session.modified = True

    details = ""
    if product.get("expiry_date"):
        details = f"Expiry date is {product['expiry_date']}."
    elif product.get("weight"):
        details = f"Weight is {product['weight']}."

    text = f"The item is {name}. {details} Price {price} rupees."
    speech_queue.put(text)

    return jsonify({
        "status": "ok",
        "product": product,
        "text": text
    })

# =========================================================
# CART
# =========================================================

@app.route("/add_to_cart", methods=["POST"])
def add_to_cart():
    data = request.get_json()
    name = data.get("name")
    price = float(data.get("price", 0))
    weight = data.get("weight")

    if "cart" not in session:
        session["cart"] = []

    cart = session["cart"]
    for item in cart:
        if item["name"] == name:
            item["qty"] += 1
            item["subtotal"] = item["qty"] * item["price"]
            session.modified = True
            return jsonify({"status": "ok"})

    cart.append({
        "name": name,
        "price": price,
        "qty": 1,
        "weight": weight,
        "subtotal": price
    })

    session["cart"] = cart
    session.modified = True
    return jsonify({"status": "ok"})

@app.route("/remove_one", methods=["POST"])
def remove_one():
    data = request.get_json()
    name = data.get("name")
    cart = session.get("cart", [])

    for item in cart:
        if item["name"] == name:
            item["qty"] -= 1
            item["subtotal"] = item["qty"] * item["price"]
            if item["qty"] <= 0:
                cart.remove(item)
            break

    session["cart"] = cart
    session.modified = True
    return jsonify({"status": "ok"})

# =========================================================
# VERIFICATION
# =========================================================

@app.route("/verify_product", methods=["POST"])
def verify_product_route():
    verified = verifier.verify_product()
    msg = "Product verified successfully." if verified else "Product verification failed."
    speech_queue.put(msg)
    return jsonify({"status": "ok" if verified else "fail"})

# =========================================================
# 🔥 DYNAMIC PAYMENT QR (ADDED — NOTHING ELSE TOUCHED)
# =========================================================

UPI_ID = "1234567890@bank"
MERCHANT_NAME = "EchoCart"

@app.route("/payment")
def payment():
    amount = request.args.get("amount")

    upi_url = (
        f"upi://pay?"
        f"pa={UPI_ID}&"
        f"pn={MERCHANT_NAME}&"
        f"am={amount}&"
        f"cu=INR"
    )

    qr = qrcode.make(upi_url)
    buffer = io.BytesIO()
    qr.save(buffer, format="PNG")
    qr_base64 = base64.b64encode(buffer.getvalue()).decode()

    return render_template(
        "payment.html",
        qr_code=qr_base64,
        amount=amount
    )

# =========================================================
# RUN APP
# =========================================================

if __name__ == "__main__":

    def open_browser():
        time.sleep(2)
        webbrowser.open_new("http://127.0.0.1:5000/")

    threading.Thread(target=open_browser, daemon=True).start()

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True,
        use_reloader=False
    )
