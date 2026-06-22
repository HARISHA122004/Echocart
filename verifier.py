import cv2
import numpy as np
import tensorflow as tf
from flask import session

# ------------------- LOAD MODEL -------------------
interpreter = tf.lite.Interpreter(model_path="model/product_model.tflite")
interpreter.allocate_tensors()

input_details = interpreter.get_input_details()
output_details = interpreter.get_output_details()

# ------------------- LOAD LABELS -------------------
with open("model/labels.txt") as f:
    labels = [line.strip() for line in f.readlines()]

CONFIDENCE_THRESHOLD = 0.75  # minimum confidence to accept prediction

# ------------------- HELPER FUNCTIONS -------------------
def normalize_name(name):
    """Normalize product name for comparison"""
    return name.strip().lower().replace("-", "").replace(" ", "")

# ------------------- VERIFY PRODUCT -------------------
def verify_product():
    # 1️⃣ Get scanned product from session
    scanned_product = session.get("scanned_product")

    if not scanned_product:
        print("No product scanned yet!")
        return False

    # 2️⃣ Open camera
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Camera not opened!")
        return False

    # 3️⃣ Capture one frame
    ret, frame = cap.read()
    cap.release()

    if not ret:
        print("Failed to capture image!")
        return False

    # 4️⃣ Preprocess image
    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)  # Convert BGR → RGB
    img = cv2.resize(frame_rgb, (224, 224))
    img = img.astype(np.float32) / 255.0
    img = np.expand_dims(img, axis=0)

    # 5️⃣ Run model
    interpreter.set_tensor(input_details[0]['index'], img)
    interpreter.invoke()
    output = interpreter.get_tensor(output_details[0]['index'])[0]

    predicted_index = np.argmax(output)
    confidence = output[predicted_index]
    predicted_product = labels[predicted_index]

    # 6️⃣ Debug prints
    print(f"Scanned Product (raw): '{scanned_product}'")
    print(f"Predicted Product (raw): '{predicted_product}'")
    print(f"Scanned Product (normalized): '{normalize_name(scanned_product)}'")
    print(f"Predicted Product (normalized): '{normalize_name(predicted_product)}'")
    print(f"Confidence: {confidence:.2f}")

    # 7️⃣ Check confidence threshold
    if confidence < CONFIDENCE_THRESHOLD:
        print("Confidence too low!")
        return False

    # 8️⃣ Compare predicted vs scanned with normalization
    if normalize_name(predicted_product) == normalize_name(scanned_product):
        print("Product verified successfully!")
        return True
    else:
        print("Product mismatch!")
        return False
