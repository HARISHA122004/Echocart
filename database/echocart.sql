USE echocart;

CREATE TABLE products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    barcode VARCHAR(100) UNIQUE,
    name VARCHAR(255),
    expiry_date VARCHAR(50),
    price DECIMAL(10,2)
);

CREATE TABLE drypro (
    id INT AUTO_INCREMENT PRIMARY KEY,
    barcode VARCHAR(100) UNIQUE,
    name VARCHAR(255),
    weight VARCHAR(50),
    price DECIMAL(10,2)
);




