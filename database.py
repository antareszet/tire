import sqlite3
import os


def init_db():
    os.makedirs('instance', exist_ok=True)

    conn = sqlite3.connect('instance/storage.db')
    cursor = conn.cursor()

    # Таблица клиентов с новыми полями
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT,
            car_model TEXT,
            car_number TEXT,
            passport_series TEXT,
            passport_number TEXT,
            passport_issued_by TEXT,
            passport_issue_date TEXT,
            address TEXT,
            notes TEXT,
            created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Таблица мест хранения
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS storage_cells (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cell_code TEXT UNIQUE NOT NULL,
            status TEXT DEFAULT 'free',
            size TEXT DEFAULT 'standard'
        )
    ''')

    # Таблица договоров/размещений
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS contracts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER NOT NULL,
            cell_id INTEGER NOT NULL,
            start_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            end_date TIMESTAMP,
            status TEXT DEFAULT 'active',
            notes TEXT,
            FOREIGN KEY (client_id) REFERENCES clients (id),
            FOREIGN KEY (cell_id) REFERENCES storage_cells (id)
        )
    ''')

    # Создаем 20 мест по умолчанию
    for i in range(1, 21):
        cell_code = f"A-{i:02d}"
        cursor.execute(
            'INSERT OR IGNORE INTO storage_cells (cell_code) VALUES (?)',
            (cell_code,)
        )

    conn.commit()
    conn.close()


def get_db_connection():
    conn = sqlite3.connect('instance/storage.db')
    conn.row_factory = sqlite3.Row
    return conn


def get_free_cells():
    """Получить список свободных мест"""
    conn = get_db_connection()
    cells = conn.execute(
        'SELECT * FROM storage_cells WHERE status = "free" ORDER BY cell_code'
    ).fetchall()
    conn.close()
    return cells


def get_client_contracts(client_id):
    """Получить активные договоры клиента"""
    conn = get_db_connection()
    contracts = conn.execute('''
        SELECT ct.*, s.cell_code 
        FROM contracts ct
        JOIN storage_cells s ON ct.cell_id = s.id
        WHERE ct.client_id = ? AND ct.status = 'active'
        ORDER BY ct.start_date DESC
    ''', (client_id,)).fetchall()
    conn.close()
    return contracts


def assign_cell_to_client(client_id, cell_id, notes=''):
    """Назначить место клиенту"""
    conn = get_db_connection()

    # Создаем договор
    conn.execute('''
        INSERT INTO contracts (client_id, cell_id, notes)
        VALUES (?, ?, ?)
    ''', (client_id, cell_id, notes))

    # Обновляем статус места
    conn.execute('''
        UPDATE storage_cells SET status = 'occupied' WHERE id = ?
    ''', (cell_id,))

    conn.commit()
    conn.close()


def release_cell(contract_id):
    """Освободить место (завершить договор)"""
    conn = get_db_connection()

    # Получаем ID ячейки для этого договора
    cell_id = conn.execute(
        'SELECT cell_id FROM contracts WHERE id = ?', (contract_id,)
    ).fetchone()[0]

    # Завершаем договор
    conn.execute('''
        UPDATE contracts 
        SET status = 'completed', end_date = CURRENT_TIMESTAMP 
        WHERE id = ?
    ''', (contract_id,))

    # Освобождаем место
    conn.execute('''
        UPDATE storage_cells SET status = 'free' WHERE id = ?
    ''', (cell_id,))

    conn.commit()
    conn.close()