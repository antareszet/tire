from flask import Flask, render_template, request, redirect, url_for, flash
import database as db

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'  # Нужно для flash сообщений


@app.route('/')
def index():
    conn = db.get_db_connection()

    total_cells = conn.execute('SELECT COUNT(*) FROM storage_cells').fetchone()[0]
    free_cells = conn.execute(
        'SELECT COUNT(*) FROM storage_cells WHERE status = "free"'
    ).fetchone()[0]
    occupied_cells = total_cells - free_cells

    active_contracts = conn.execute('''
        SELECT c.full_name, s.cell_code, ct.start_date, ct.id as contract_id
        FROM contracts ct
        JOIN clients c ON ct.client_id = c.id
        JOIN storage_cells s ON ct.cell_id = s.id
        WHERE ct.status = "active"
        ORDER BY ct.start_date DESC
        LIMIT 5
    ''').fetchall()

    conn.close()

    return render_template('index.html',
                           total_cells=total_cells,
                           free_cells=free_cells,
                           occupied_cells=occupied_cells,
                           active_contracts=active_contracts)


@app.route('/clients')
def clients():
    conn = db.get_db_connection()
    clients = conn.execute('''
        SELECT c.*, 
               (SELECT COUNT(*) FROM contracts WHERE client_id = c.id AND status = 'active') as active_contracts
        FROM clients c 
        ORDER BY created_date DESC
    ''').fetchall()
    conn.close()
    return render_template('clients.html', clients=clients)


@app.route('/client/<int:client_id>')
def client_detail(client_id):
    """Детальная страница клиента"""
    conn = db.get_db_connection()

    # Информация о клиенте
    client = conn.execute(
        'SELECT * FROM clients WHERE id = ?', (client_id,)
    ).fetchone()

    # Активные договоры клиента
    contracts = conn.execute('''
        SELECT ct.*, s.cell_code 
        FROM contracts ct
        JOIN storage_cells s ON ct.cell_id = s.id
        WHERE ct.client_id = ? AND ct.status = 'active'
        ORDER BY ct.start_date DESC
    ''', (client_id,)).fetchall()

    conn.close()

    if client is None:
        flash('Клиент не найден', 'error')
        return redirect(url_for('clients'))

    return render_template('client_detail.html',
                           client=client,
                           contracts=contracts)


@app.route('/add_client', methods=['GET', 'POST'])
def add_client():
    if request.method == 'POST':
        # Основная информация
        full_name = request.form['full_name']
        phone = request.form['phone']
        email = request.form.get('email', '')
        address = request.form.get('address', '')

        # Автомобиль
        car_model = request.form.get('car_model', '')
        car_number = request.form.get('car_number', '')

        # Паспортные данные
        passport_series = request.form.get('passport_series', '')
        passport_number = request.form.get('passport_number', '')
        passport_issued_by = request.form.get('passport_issued_by', '')
        passport_issue_date = request.form.get('passport_issue_date', '')

        # Дополнительно
        notes = request.form.get('notes', '')

        conn = db.get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO clients (full_name, phone, email, address, 
                               car_model, car_number,
                               passport_series, passport_number, passport_issued_by, passport_issue_date,
                               notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (full_name, phone, email, address,
              car_model, car_number,
              passport_series, passport_number, passport_issued_by, passport_issue_date,
              notes))
        client_id = cursor.lastrowid
        conn.commit()
        conn.close()

        flash('Клиент успешно добавлен!', 'success')
        return redirect(url_for('client_detail', client_id=client_id))

    return render_template('add_client.html')


@app.route('/edit_client/<int:client_id>', methods=['POST'])
def edit_client(client_id):
    """Редактирование данных клиента"""
    if request.method == 'POST':
        # Получаем данные из формы
        full_name = request.form['full_name']
        phone = request.form['phone']
        email = request.form.get('email', '')
        address = request.form.get('address', '')
        car_model = request.form.get('car_model', '')
        car_number = request.form.get('car_number', '')
        notes = request.form.get('notes', '')

        conn = db.get_db_connection()
        conn.execute('''
            UPDATE clients 
            SET full_name = ?, phone = ?, email = ?, address = ?, 
                car_model = ?, car_number = ?, notes = ?
            WHERE id = ?
        ''', (full_name, phone, email, address, car_model, car_number, notes, client_id))
        conn.commit()
        conn.close()

        flash('Данные клиента успешно обновлены!', 'success')
        return redirect(url_for('client_detail', client_id=client_id))


@app.route('/assign_cell/<int:client_id>', methods=['GET', 'POST'])
def assign_cell(client_id):
    """Принять шины на хранение (назначить место клиенту)"""
    conn = db.get_db_connection()
    client = conn.execute(
        'SELECT * FROM clients WHERE id = ?', (client_id,)
    ).fetchone()
    conn.close()

    if client is None:
        flash('Клиент не найден', 'error')
        return redirect(url_for('clients'))

    if request.method == 'POST':
        cell_id = request.form['cell_id']
        notes = request.form.get('notes', '')

        db.assign_cell_to_client(client_id, cell_id, notes)
        flash(f'Шины приняты на хранение!', 'success')
        return redirect(url_for('client_detail', client_id=client_id))

    # GET запрос - показываем форму
    free_cells = db.get_free_cells()
    return render_template('assign_cell.html',
                           client=client,
                           free_cells=free_cells)


@app.route('/release_cell/<int:contract_id>')
def release_cell(contract_id):
    """Выдать шины (освободить место)"""
    db.release_cell(contract_id)
    flash('Шины выданы клиенту. Место освобождено.', 'success')
    return redirect(request.referrer or url_for('index'))


@app.route('/print_contract/<int:contract_id>')
def print_contract(contract_id):
    """Генерация договора для печати"""
    conn = db.get_db_connection()

    contract = conn.execute('''
        SELECT ct.*, c.*, s.cell_code
        FROM contracts ct
        JOIN clients c ON ct.client_id = c.id
        JOIN storage_cells s ON ct.cell_id = s.id
        WHERE ct.id = ?
    ''', (contract_id,)).fetchone()

    conn.close()

    if contract is None:
        flash('Договор не найден', 'error')
        return redirect(url_for('index'))

    # Генерируем HTML для печати
    from datetime import datetime
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>Договор хранения шин №{contract['id']}</title>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 20px; }}
            .header {{ text-align: center; margin-bottom: 30px; }}
            .contract-info {{ margin: 20px 0; }}
            .signatures {{ margin-top: 50px; }}
            .section {{ margin: 15px 0; }}
            @media print {{ 
                .no-print {{ display: none; }}
                body {{ margin: 0; }}
            }}
        </style>
    </head>
    <body>
        <button class="no-print" onclick="window.print()" style="padding: 10px; margin-bottom: 20px;">
            🖨️ Печать договора
        </button>

        <div class="header">
            <h2>ДОГОВОР ХРАНЕНИЯ ШИН № {contract['id']}</h2>
            <p>г. Москва • {datetime.now().strftime('%d.%m.%Y')}</p>
        </div>

        <div class="section">
            <p><strong>Исполнитель:</strong> Склад хранения шин "ВашСклад"</p>
            <p><strong>Клиент:</strong> {contract['full_name']}</p>
            <p><strong>Паспорт:</strong> {contract['passport_series'] or ''} {contract['passport_number'] or ''}, 
            выдан: {contract['passport_issued_by'] or ''} {contract['passport_issue_date'] or ''}</p>
            <p><strong>Адрес:</strong> {contract['address'] or ''}</p>
            <p><strong>Телефон:</strong> {contract['phone']}</p>
        </div>

        <div class="section">
            <h3>1. ПРЕДМЕТ ДОГОВОРА</h3>
            <p>Исполнитель обязуется хранить шины Клиента на складе по адресу: Место {contract['cell_code']}</p>
            <p>Дата приема на хранение: {contract['start_date'][:10]}</p>
            <p>Примечание: {contract['notes'] or 'не указано'}</p>
        </div>

        <div class="section">
            <h3>2. УСЛОВИЯ ХРАНЕНИЯ</h3>
            <p>• Шины хранятся в сухом отапливаемом помещении</p>
            <p>• Гарантируется защита от влаги и прямых солнечных лучей</p>
            <p>• Клиент может забрать шины в рабочее время склада</p>
        </div>

        <div class="signatures">
            <div style="float: left; width: 45%;">
                <p><strong>Исполнитель:</strong> _________________</p>
                <p>Подпись, печать</p>
            </div>
            <div style="float: right; width: 45%;">
                <p><strong>Клиент:</strong> _________________</p>
                <p>{contract['full_name']}</p>
            </div>
            <div style="clear: both;"></div>
        </div>
    </body>
    </html>
    """

    return html_content


@app.route('/search')
def search():
    """Поиск клиентов"""
    query = request.args.get('q', '')
    if query:
        conn = db.get_db_connection()
        clients = conn.execute('''
            SELECT * FROM clients 
            WHERE full_name LIKE ? OR phone LIKE ? OR car_model LIKE ?
            ORDER BY full_name
        ''', (f'%{query}%', f'%{query}%', f'%{query}%')).fetchall()
        conn.close()
    else:
        clients = []

    return render_template('search.html', clients=clients, query=query)


@app.route('/storage')
def storage():
    conn = db.get_db_connection()
    cells = conn.execute('''
        SELECT s.*, c.full_name, ct.start_date, ct.id as contract_id
        FROM storage_cells s
        LEFT JOIN contracts ct ON s.id = ct.cell_id AND ct.status = 'active'
        LEFT JOIN clients c ON ct.client_id = c.id
        ORDER BY s.cell_code
    ''').fetchall()
    conn.close()
    return render_template('storage.html', cells=cells)


if __name__ == '__main__':
    db.init_db()
    app.run(debug=True)