
-- ==========================================
-- EMPLOYEE MANAGEMENT SYSTEM
-- DATABASE SETUP
-- ==========================================

CREATE DATABASE IF NOT EXISTS employee_management_db
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

USE employee_management_db;


-- ==========================================
-- EMPLOYEES TABLE
-- ==========================================

CREATE TABLE IF NOT EXISTS employees (

    id INT AUTO_INCREMENT PRIMARY KEY,

    name VARCHAR(100) NOT NULL,

    email VARCHAR(150) NOT NULL UNIQUE,

    phone VARCHAR(15) NOT NULL,

    department VARCHAR(100) NOT NULL,

    designation VARCHAR(100) NOT NULL,

    salary DECIMAL(10, 2) NOT NULL,

    joining_date DATE NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CHECK (salary >= 0)

);


-- ==========================================
-- USERS TABLE
-- ==========================================

CREATE TABLE IF NOT EXISTS users (

    id INT AUTO_INCREMENT PRIMARY KEY,

    username VARCHAR(50) NOT NULL UNIQUE,

    email VARCHAR(150) NOT NULL UNIQUE,

    password_hash VARCHAR(255) NOT NULL,

    role ENUM('admin', 'staff')
    NOT NULL DEFAULT 'staff',

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

);
