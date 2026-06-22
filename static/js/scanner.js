console.log("scanner.js loaded");

const statusEl = document.getElementById("status");
let lastScan = "";
let scanning = false;

function setStatus(msg) {
    statusEl.textContent = msg;
}

// QuaggaJS configuration
const config = {
    inputStream: {
        name: "Live",
        type: "LiveStream",
        target: document.querySelector("#interactive"),
        constraints: {
            facingMode: "environment",
            width: 640,
            height: 480
        }
    },
    decoder: {
        readers: ["ean_reader", "ean_13_reader", "upc_reader"]
    },
    locate: true
};

// Start scanner
function startScanner() {
    if (scanning) return;

    setStatus("Starting camera...");

    Quagga.init(config, function(err) {
        if (err) {
            console.error("Quagga init error:", err);
            setStatus("Camera error, check console");
            return;
        }

        Quagga.start();
        scanning = true;
        setStatus("Camera active — point barcode inside the box");
        console.log("Quagga started");
    });

    // When barcode detected
    Quagga.onDetected(function(data) {
        const code = data.codeResult?.code;
        if (!code) return;

        if (code === lastScan) return;
        lastScan = code;

        console.log("SCANNED:", code);
        setStatus("Scanned: " + code);

        // 🔥 FETCH CALL TO FLASK BACKEND
        fetch("/scan", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ barcode: code })
        })
        .then(res => res.json())
        .then(data => {
            console.log("SERVER:", data);

            if (data.status === "ok") {
                setStatus("✔ " + data.product.name);
            } else {
                setStatus("✖ " + data.message);
            }
        })
        .catch(err => {
            console.error("Fetch error:", err);
            setStatus("Server error");
        });

        setTimeout(() => { lastScan = ""; }, 1500);
    });
}

// Request camera & start
navigator.mediaDevices.getUserMedia({ video: true })
.then(stream => startScanner())
.catch(err => {
    console.error("Camera blocked:", err);
    setStatus("Camera blocked — allow permission!");
});
