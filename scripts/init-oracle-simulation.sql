-- Create schemas for different payment interfaces
CREATE SCHEMA IF NOT EXISTS atm_data;
CREATE SCHEMA IF NOT EXISTS visa_data;
CREATE SCHEMA IF NOT EXISTS mds_data;
CREATE SCHEMA IF NOT EXISTS cis_data;

-- ATM Transactions Table
CREATE TABLE atm_data.transactions (
    id SERIAL PRIMARY KEY,
    transaction_id VARCHAR(50) UNIQUE NOT NULL,
    atm_id VARCHAR(20) NOT NULL,
    transaction_type VARCHAR(20) NOT NULL, -- WITHDRAWAL, BALANCE, TRANSFER
    amount DECIMAL(15,2),
    status VARCHAR(20) NOT NULL, -- SUCCESS, REJECTED_TECHNICAL, REJECTED_FUNCTIONAL
    rejection_code VARCHAR(10),
    transaction_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processing_time_ms INTEGER,
    card_type VARCHAR(20),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- VISA Transactions Table
CREATE TABLE visa_data.transactions (
    id SERIAL PRIMARY KEY,
    transaction_id VARCHAR(50) UNIQUE NOT NULL,
    merchant_id VARCHAR(20) NOT NULL,
    transaction_type VARCHAR(20) NOT NULL, -- PURCHASE, REFUND, AUTHORIZATION
    amount DECIMAL(15,2),
    currency_code VARCHAR(3) DEFAULT 'EUR',
    status VARCHAR(20) NOT NULL,
    rejection_code VARCHAR(10),
    transaction_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processing_time_ms INTEGER,
    card_type VARCHAR(20),
    country_code VARCHAR(2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- MDS (Merchant Data Services) Table
CREATE TABLE mds_data.transactions (
    id SERIAL PRIMARY KEY,
    transaction_id VARCHAR(50) UNIQUE NOT NULL,
    service_type VARCHAR(30) NOT NULL, -- DATA_SYNC, MERCHANT_UPDATE, CONFIG_CHANGE
    merchant_id VARCHAR(20),
    status VARCHAR(20) NOT NULL,
    rejection_code VARCHAR(10),
    transaction_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processing_time_ms INTEGER,
    data_size_kb INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- CIS (Card Information Services) Table
CREATE TABLE cis_data.transactions (
    id SERIAL PRIMARY KEY,
    transaction_id VARCHAR(50) UNIQUE NOT NULL,
    service_type VARCHAR(30) NOT NULL, -- CARD_VALIDATION, BIN_LOOKUP, FRAUD_CHECK
    status VARCHAR(20) NOT NULL,
    rejection_code VARCHAR(10),
    transaction_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processing_time_ms INTEGER,
    risk_score INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for performance
CREATE INDEX idx_atm_transaction_time ON atm_data.transactions(transaction_time);
CREATE INDEX idx_atm_status ON atm_data.transactions(status);
CREATE INDEX idx_visa_transaction_time ON visa_data.transactions(transaction_time);
CREATE INDEX idx_visa_status ON visa_data.transactions(status);
CREATE INDEX idx_mds_transaction_time ON mds_data.transactions(transaction_time);
CREATE INDEX idx_mds_status ON mds_data.transactions(status);
CREATE INDEX idx_cis_transaction_time ON cis_data.transactions(transaction_time);
CREATE INDEX idx_cis_status ON cis_data.transactions(status);

-- Insert sample data for testing
INSERT INTO atm_data.transactions (transaction_id, atm_id, transaction_type, amount, status, transaction_time, processing_time_ms, card_type) VALUES
('ATM001', 'ATM_001', 'WITHDRAWAL', 100.00, 'SUCCESS', NOW() - INTERVAL '5 minutes', 1200, 'VISA'),
('ATM002', 'ATM_002', 'BALANCE', 0.00, 'SUCCESS', NOW() - INTERVAL '3 minutes', 800, 'MASTERCARD'),
('ATM003', 'ATM_001', 'WITHDRAWAL', 200.00, 'REJECTED_TECHNICAL', NOW() - INTERVAL '2 minutes', 5000, 'VISA'),
('ATM004', 'ATM_003', 'TRANSFER', 50.00, 'SUCCESS', NOW() - INTERVAL '1 minute', 1500, 'VISA');

INSERT INTO visa_data.transactions (transaction_id, merchant_id, transaction_type, amount, status, transaction_time, processing_time_ms, card_type, country_code) VALUES
('VISA001', 'MERCH_001', 'PURCHASE', 25.50, 'SUCCESS', NOW() - INTERVAL '4 minutes', 900, 'VISA', 'FR'),
('VISA002', 'MERCH_002', 'PURCHASE', 150.00, 'SUCCESS', NOW() - INTERVAL '3 minutes', 1100, 'MASTERCARD', 'FR'),
('VISA003', 'MERCH_001', 'REFUND', 25.50, 'REJECTED_FUNCTIONAL', NOW() - INTERVAL '2 minutes', 2000, 'VISA', 'FR'),
('VISA004', 'MERCH_003', 'AUTHORIZATION', 500.00, 'SUCCESS', NOW() - INTERVAL '1 minute', 700, 'AMEX', 'US');

INSERT INTO mds_data.transactions (transaction_id, service_type, merchant_id, status, transaction_time, processing_time_ms, data_size_kb) VALUES
('MDS001', 'DATA_SYNC', 'MERCH_001', 'SUCCESS', NOW() - INTERVAL '6 minutes', 3000, 150),
('MDS002', 'MERCHANT_UPDATE', 'MERCH_002', 'SUCCESS', NOW() - INTERVAL '4 minutes', 2500, 75),
('MDS003', 'CONFIG_CHANGE', 'MERCH_001', 'REJECTED_TECHNICAL', NOW() - INTERVAL '2 minutes', 8000, 200),
('MDS004', 'DATA_SYNC', 'MERCH_003', 'SUCCESS', NOW() - INTERVAL '1 minute', 2800, 120);

INSERT INTO cis_data.transactions (transaction_id, service_type, status, transaction_time, processing_time_ms, risk_score) VALUES
('CIS001', 'CARD_VALIDATION', 'SUCCESS', NOW() - INTERVAL '5 minutes', 400, 15),
('CIS002', 'BIN_LOOKUP', 'SUCCESS', NOW() - INTERVAL '4 minutes', 300, 5),
('CIS003', 'FRAUD_CHECK', 'REJECTED_FUNCTIONAL', NOW() - INTERVAL '3 minutes', 1200, 85),
('CIS004', 'CARD_VALIDATION', 'SUCCESS', NOW() - INTERVAL '1 minute', 450, 20);

-- Create a function to generate random test data (for continuous simulation)
CREATE OR REPLACE FUNCTION generate_test_data() RETURNS void AS $$
DECLARE
    i INTEGER;
    interfaces TEXT[] := ARRAY['ATM', 'VISA', 'MDS', 'CIS'];
    statuses TEXT[] := ARRAY['SUCCESS', 'REJECTED_TECHNICAL', 'REJECTED_FUNCTIONAL'];
    interface_name TEXT;
    status_name TEXT;
BEGIN
    FOR i IN 1..10 LOOP
        interface_name := interfaces[1 + (random() * (array_length(interfaces, 1) - 1))::int];
        status_name := statuses[1 + (random() * (array_length(statuses, 1) - 1))::int];
        
        CASE interface_name
            WHEN 'ATM' THEN
                INSERT INTO atm_data.transactions (transaction_id, atm_id, transaction_type, amount, status, transaction_time, processing_time_ms, card_type)
                VALUES (
                    'ATM' || EXTRACT(EPOCH FROM NOW())::bigint || i,
                    'ATM_' || LPAD((random() * 999)::int::text, 3, '0'),
                    (ARRAY['WITHDRAWAL', 'BALANCE', 'TRANSFER'])[1 + (random() * 2)::int],
                    (random() * 500 + 10)::decimal(15,2),
                    status_name,
                    NOW(),
                    (random() * 3000 + 500)::int,
                    (ARRAY['VISA', 'MASTERCARD', 'AMEX'])[1 + (random() * 2)::int]
                );
            WHEN 'VISA' THEN
                INSERT INTO visa_data.transactions (transaction_id, merchant_id, transaction_type, amount, status, transaction_time, processing_time_ms, card_type, country_code)
                VALUES (
                    'VISA' || EXTRACT(EPOCH FROM NOW())::bigint || i,
                    'MERCH_' || LPAD((random() * 999)::int::text, 3, '0'),
                    (ARRAY['PURCHASE', 'REFUND', 'AUTHORIZATION'])[1 + (random() * 2)::int],
                    (random() * 1000 + 5)::decimal(15,2),
                    status_name,
                    NOW(),
                    (random() * 2000 + 300)::int,
                    (ARRAY['VISA', 'MASTERCARD', 'AMEX'])[1 + (random() * 2)::int],
                    (ARRAY['FR', 'US', 'GB', 'DE'])[1 + (random() * 3)::int]
                );
            WHEN 'MDS' THEN
                INSERT INTO mds_data.transactions (transaction_id, service_type, merchant_id, status, transaction_time, processing_time_ms, data_size_kb)
                VALUES (
                    'MDS' || EXTRACT(EPOCH FROM NOW())::bigint || i,
                    (ARRAY['DATA_SYNC', 'MERCHANT_UPDATE', 'CONFIG_CHANGE'])[1 + (random() * 2)::int],
                    'MERCH_' || LPAD((random() * 999)::int::text, 3, '0'),
                    status_name,
                    NOW(),
                    (random() * 5000 + 1000)::int,
                    (random() * 300 + 50)::int
                );
            WHEN 'CIS' THEN
                INSERT INTO cis_data.transactions (transaction_id, service_type, status, transaction_time, processing_time_ms, risk_score)
                VALUES (
                    'CIS' || EXTRACT(EPOCH FROM NOW())::bigint || i,
                    (ARRAY['CARD_VALIDATION', 'BIN_LOOKUP', 'FRAUD_CHECK'])[1 + (random() * 2)::int],
                    status_name,
                    NOW(),
                    (random() * 1500 + 200)::int,
                    (random() * 100)::int
                );
        END CASE;
    END LOOP;
END;
$$ LANGUAGE plpgsql;
