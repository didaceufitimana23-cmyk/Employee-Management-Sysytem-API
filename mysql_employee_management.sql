-- Employee Management System - XAMPP / phpMyAdmin import
-- 1. Open phpMyAdmin
-- 2. Choose Import
-- 3. Select this file
-- 4. Click Import

CREATE DATABASE IF NOT EXISTS employee_management_system
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE employee_management_system;

CREATE TABLE IF NOT EXISTS role (
  role_id SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
  role_name VARCHAR(30) NOT NULL,
  description TEXT NULL,
  PRIMARY KEY (role_id),
  UNIQUE KEY uq_role_name (role_name)
) ENGINE=InnoDB;

INSERT INTO role (role_name, description) VALUES
  ('SUPER_ADMIN', 'Platform super administrator'),
  ('ADMIN', 'Company administrator'),
  ('HR', 'Human resources manager'),
  ('EMPLOYEE', 'Company employee')
ON DUPLICATE KEY UPDATE description = VALUES(description);

CREATE TABLE IF NOT EXISTS company (
  company_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  company_name VARCHAR(150) NOT NULL,
  registration_number VARCHAR(100) NOT NULL,
  registration_certificate TEXT NOT NULL,
  phone VARCHAR(30) NULL,
  email VARCHAR(150) NULL,
  address TEXT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
  approved_by BIGINT UNSIGNED NULL,
  rejection_reason TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (company_id),
  UNIQUE KEY uq_company_registration_number (registration_number),
  UNIQUE KEY uq_company_email (email),
  KEY ix_company_approved_by (approved_by)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS department (
  department_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  company_id BIGINT UNSIGNED NOT NULL,
  department_name VARCHAR(100) NOT NULL,
  description TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (department_id),
  UNIQUE KEY uq_department_company_name (company_id, department_name),
  KEY ix_department_company_id (company_id),
  CONSTRAINT fk_department_company FOREIGN KEY (company_id)
    REFERENCES company(company_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS employee (
  employee_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  company_id BIGINT UNSIGNED NOT NULL,
  department_id BIGINT UNSIGNED NULL,
  employee_number VARCHAR(50) NOT NULL,
  national_id VARCHAR(50) NOT NULL,
  first_name VARCHAR(100) NOT NULL,
  last_name VARCHAR(100) NOT NULL,
  email VARCHAR(150) NULL,
  phone VARCHAR(30) NULL,
  position VARCHAR(100) NULL,
  salary DECIMAL(15,2) NULL,
  employment_date DATE NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (employee_id),
  UNIQUE KEY uq_employee_company_number (company_id, employee_number),
  UNIQUE KEY uq_employee_national_id (national_id),
  KEY ix_employee_company_id (company_id),
  KEY ix_employee_department_id (department_id),
  CONSTRAINT fk_employee_company FOREIGN KEY (company_id)
    REFERENCES company(company_id),
  CONSTRAINT fk_employee_department FOREIGN KEY (department_id)
    REFERENCES department(department_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS user_account (
  user_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  company_id BIGINT UNSIGNED NULL,
  employee_id BIGINT UNSIGNED NULL,
  role_id SMALLINT UNSIGNED NOT NULL,
  national_id VARCHAR(50) NOT NULL,
  username VARCHAR(100) NOT NULL,
  email VARCHAR(150) NOT NULL,
  password_hash TEXT NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
  status_managed_by BIGINT UNSIGNED NULL,
  last_login DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id),
  UNIQUE KEY uq_user_national_id (national_id),
  UNIQUE KEY uq_user_username (username),
  UNIQUE KEY uq_user_email (email),
  UNIQUE KEY uq_user_employee_id (employee_id),
  KEY ix_user_company_id (company_id),
  KEY ix_user_role_id (role_id),
  KEY ix_user_status_managed_by (status_managed_by),
  CONSTRAINT fk_user_company FOREIGN KEY (company_id)
    REFERENCES company(company_id) ON DELETE CASCADE,
  CONSTRAINT fk_user_employee FOREIGN KEY (employee_id)
    REFERENCES employee(employee_id) ON DELETE SET NULL,
  CONSTRAINT fk_user_role FOREIGN KEY (role_id)
    REFERENCES role(role_id),
  CONSTRAINT fk_user_status_manager FOREIGN KEY (status_managed_by)
    REFERENCES user_account(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;

ALTER TABLE company
  ADD CONSTRAINT fk_company_approved_by
  FOREIGN KEY (approved_by) REFERENCES user_account(user_id) ON DELETE SET NULL;

CREATE TABLE IF NOT EXISTS transaction_pin (
  pin_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id BIGINT UNSIGNED NOT NULL,
  pin_hash TEXT NOT NULL,
  failed_attempts INT NOT NULL DEFAULT 0,
  locked_until DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (pin_id),
  UNIQUE KEY uq_pin_user_id (user_id),
  CONSTRAINT fk_pin_user FOREIGN KEY (user_id)
    REFERENCES user_account(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS audit_log (
  audit_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id BIGINT UNSIGNED NULL,
  action VARCHAR(100) NOT NULL,
  table_name VARCHAR(100) NULL,
  record_id BIGINT UNSIGNED NULL,
  description TEXT NULL,
  ip_address VARCHAR(45) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (audit_id),
  KEY ix_audit_user_id (user_id),
  CONSTRAINT fk_audit_user FOREIGN KEY (user_id)
    REFERENCES user_account(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS attendance (
  attendance_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  employee_id BIGINT UNSIGNED NOT NULL,
  attendance_date DATE NOT NULL,
  check_in_time DATETIME NULL,
  check_out_time DATETIME NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'PRESENT',
  notes TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (attendance_id),
  UNIQUE KEY uq_attendance_employee_day (employee_id, attendance_date),
  KEY ix_attendance_employee_id (employee_id),
  CONSTRAINT fk_attendance_employee FOREIGN KEY (employee_id)
    REFERENCES employee(employee_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS leave_request (
  leave_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  employee_id BIGINT UNSIGNED NOT NULL,
  leave_type VARCHAR(20) NOT NULL,
  start_date DATE NOT NULL,
  end_date DATE NOT NULL,
  reason TEXT NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
  reviewed_by BIGINT UNSIGNED NULL,
  reviewed_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (leave_id),
  KEY ix_leave_employee_id (employee_id),
  KEY ix_leave_reviewed_by (reviewed_by),
  CONSTRAINT chk_leave_date_range CHECK (end_date >= start_date),
  CONSTRAINT fk_leave_employee FOREIGN KEY (employee_id)
    REFERENCES employee(employee_id) ON DELETE CASCADE,
  CONSTRAINT fk_leave_reviewer FOREIGN KEY (reviewed_by)
    REFERENCES user_account(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS payroll (
  payroll_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  employee_id BIGINT UNSIGNED NOT NULL,
  period_start DATE NOT NULL,
  period_end DATE NOT NULL,
  basic_salary DECIMAL(15,2) NOT NULL,
  allowances DECIMAL(15,2) NOT NULL DEFAULT 0.00,
  deductions DECIMAL(15,2) NOT NULL DEFAULT 0.00,
  net_salary DECIMAL(15,2) NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'DRAFT',
  paid_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (payroll_id),
  UNIQUE KEY uq_payroll_employee_period (employee_id, period_start, period_end),
  KEY ix_payroll_employee_id (employee_id),
  CONSTRAINT chk_payroll_period_range CHECK (period_end >= period_start),
  CONSTRAINT fk_payroll_employee FOREIGN KEY (employee_id)
    REFERENCES employee(employee_id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- Demo account for the login page and CRUD test.
-- Email: demo.admin@example.com
-- Password: Password123!
INSERT INTO company (
  company_name,
  registration_number,
  registration_certificate,
  phone,
  email,
  address,
  status
) VALUES (
  'Demo Company',
  'DEMO-CO-001',
  'demo/company-certificate.pdf',
  '+250780000001',
  'demo.company@example.com',
  'Kigali, Rwanda',
  'ACTIVE'
) ON DUPLICATE KEY UPDATE
  company_name = VALUES(company_name),
  status = 'ACTIVE';

SET @demo_company_id = (
  SELECT company_id
  FROM company
  WHERE registration_number = 'DEMO-CO-001'
);

INSERT INTO department (company_id, department_name, description)
VALUES (@demo_company_id, 'Demo Operations', 'Demo department for login-page CRUD tests')
ON DUPLICATE KEY UPDATE description = VALUES(description);

SET @demo_department_id = (
  SELECT department_id
  FROM department
  WHERE company_id = @demo_company_id
    AND department_name = 'Demo Operations'
);

INSERT INTO employee (
  company_id,
  department_id,
  employee_number,
  national_id,
  first_name,
  last_name,
  email,
  phone,
  position,
  salary,
  employment_date,
  status
) VALUES (
  @demo_company_id,
  @demo_department_id,
  'DEMO-EMP-001',
  'DEMO-NID-001',
  'Demo',
  'Administrator',
  'demo.employee@example.com',
  '+250788000001',
  'Company Administrator',
  850000.00,
  '2026-01-01',
  'ACTIVE'
) ON DUPLICATE KEY UPDATE
  department_id = @demo_department_id,
  status = 'ACTIVE';

SET @demo_employee_id = (
  SELECT employee_id
  FROM employee
  WHERE company_id = @demo_company_id
    AND employee_number = 'DEMO-EMP-001'
);

INSERT INTO user_account (
  company_id,
  employee_id,
  role_id,
  national_id,
  username,
  email,
  password_hash,
  status
) VALUES (
  @demo_company_id,
  @demo_employee_id,
  (SELECT role_id FROM role WHERE role_name = 'ADMIN'),
  'DEMO-ADMIN-NID-001',
  'demo_admin',
  'demo.admin@example.com',
  '$2b$12$h3C0lnb3vtDhA9bXjb8z4uCsN49KcsifrquMJTd2Dg8Tw/Zm264qq',
  'ACTIVE'
) ON DUPLICATE KEY UPDATE
  company_id = @demo_company_id,
  employee_id = @demo_employee_id,
  role_id = (SELECT role_id FROM role WHERE role_name = 'ADMIN'),
  password_hash = VALUES(password_hash),
  status = 'ACTIVE';
