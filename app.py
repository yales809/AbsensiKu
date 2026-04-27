# =============================================================
# SISTEM ABSENSI SEKOLAH — Flask Backend
# Role: Admin | Wali Kelas | Kepala Sekolah
# =============================================================
from flask import (Flask, render_template, request, redirect,
                   url_for, session, flash, g, Response)
import sqlite3, os, csv, io
from datetime import date, datetime
from functools import wraps

app = Flask(__name__)
app.secret_key = 'siabsen_premium_2024_secret'
DATABASE = os.path.join(os.path.dirname(__file__), 'siabsen.db')

# ── DB Helpers ────────────────────────────────────────────
def get_db():
    db = getattr(g, '_db', None)
    if db is None:
        db = g._db = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_db(e):
    db = getattr(g, '_db', None)
    if db: db.close()

def query(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rv  = cur.fetchall(); cur.close()
    return (rv[0] if rv else None) if one else rv

def execute(sql, args=()):
    db = get_db(); db.execute(sql, args); db.commit()

# ── Init DB ───────────────────────────────────────────────
def init_db():
    db = sqlite3.connect(DATABASE)
    c  = db.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS admin (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        nama TEXT DEFAULT 'Administrator'
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS kelas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nama TEXT UNIQUE NOT NULL,
        tingkat TEXT NOT NULL
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS guru (
        id       INTEGER PRIMARY KEY AUTOINCREMENT,
        nama     TEXT NOT NULL,
        nip      TEXT,
        jabatan  TEXT DEFAULT 'Wali Kelas',
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role     TEXT NOT NULL DEFAULT 'walikelas',
        kelas_id INTEGER REFERENCES kelas(id)
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS siswa (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        nama         TEXT NOT NULL,
        nisn         TEXT,
        kelas_id     INTEGER NOT NULL REFERENCES kelas(id),
        jenis_kelamin TEXT DEFAULT 'L',
        alamat       TEXT DEFAULT ''
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS absensi (
        id       INTEGER PRIMARY KEY AUTOINCREMENT,
        siswa_id INTEGER NOT NULL REFERENCES siswa(id),
        tanggal  TEXT NOT NULL,
        status   TEXT NOT NULL CHECK(status IN ('Hadir','Izin','Sakit','Alfa')),
        guru_id  INTEGER REFERENCES guru(id),
        UNIQUE(siswa_id, tanggal)
    )''')

    # ── Seed ──────────────────────────────────────────────
    c.execute("SELECT COUNT(*) FROM admin")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO admin (username,password,nama) VALUES (?,?,?)",
                  ('admin','admin123','Administrator'))

    c.execute("SELECT COUNT(*) FROM guru WHERE role='kepsek'")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO guru (nama,jabatan,username,password,role) VALUES (?,?,?,?,?)",
                  ('Kepala Sekolah','Kepala Sekolah','kepsek','kepsek123','kepsek'))

    c.execute("SELECT COUNT(*) FROM kelas")
    if c.fetchone()[0] == 0:
        for i in range(1, 7):
            c.execute("INSERT INTO kelas (nama,tingkat) VALUES (?,?)",
                      (f'Kelas {i}', str(i)))

    c.execute("SELECT COUNT(*) FROM guru WHERE role='walikelas'")
    if c.fetchone()[0] == 0:
        wali = [
            ('Martha Efemia',       'Wali Kelas 1', 'wali1', 1),
            ('Maria Theresia Pale', 'Wali Kelas 2', 'wali2', 2),
            ('Maria Yacinta Vole',  'Wali Kelas 3', 'wali3', 3),
            ('Theodora Vinsentia',  'Wali Kelas 4', 'wali4', 4),
            ('Fransiska Fince',     'Wali Kelas 5', 'wali5', 5),
            ('Elisabet Ebang',      'Wali Kelas 6', 'wali6', 6),
        ]
        for nama, jabatan, uname, kid in wali:
            c.execute("INSERT INTO guru (nama,jabatan,username,password,role,kelas_id) VALUES (?,?,?,?,?,?)",
                      (nama, jabatan, uname, 'wali123', 'walikelas', kid))

    c.execute("SELECT COUNT(*) FROM siswa")
    if c.fetchone()[0] == 0:
        siswa_data = [
            # (nama, nisn, kelas_id, jenis_kelamin)
            ('Aprilinus Rifaldi','3197615958',1,'L'),
            ('Barbara Ivanna Cheisa Bata','3180899364',1,'P'),
            ('Damian Leonard Jason Lino','3191723470',1,'L'),
            ('Elisabeth Evalina Karwayu','3191660125',1,'P'),
            ('Felisitas Cardila Putri','3191604106',1,'P'),
            ('Fransisco Rafaelo Devano','3186484244',1,'L'),
            ('Fransiskus Champillas Guido','3186536978',1,'L'),
            ('Immanuel Davin Adeleo','3186400500',1,'L'),
            ('Maria Christiani Gevanaya','3193770693',1,'P'),
            ('Maria Misela Djawa','3198584254',1,'P'),
            ('Maria Rensiana Nona Reni','3198706055',1,'P'),
            ('Maria Vena Natalia','3195485794',1,'P'),
            ('Meiliana Yosefin Waltina','3194547124',1,'P'),
            ('Michael Berlino','3190816471',1,'L'),
            ('Michaela Efrata Digu','3194126860',1,'P'),
            ('Muhamad Kairul Anang','3188494535',1,'L'),
            ('Nathasya Cieltris','3192201411',1,'P'),
            ('Theodarus Michael Kleruk','3187737830',1,'L'),
            ('Yohanes Yuleon','3196181795',1,'L'),
            ('Aprilia Cherin Bell','3188216424',2,'P'),
            ('Arifa Zubaidah Tanjung','3189708173',2,'P'),
            ('Elisabet Aprilia','3187129126',2,'P'),
            ('Eufrasia Lavenia Kemohun','3186086932',2,'P'),
            ('Marfelino Saputra Lewar','3174983088',2,'L'),
            ('Maria Alfarin Sengi Jadhi','3173690501',2,'P'),
            ('Michael Kevin Moang Jawa','3174506735',2,'L'),
            ('Misahel Alfred Wakor','3189694801',2,'L'),
            ('Romario Fransisko','3177414412',2,'L'),
            ('Yohanes Andika Mariano','3188413969',2,'L'),
            ('Yonadya Jelin Miso','3184418866',2,'P'),
            ('Yosep Paskalis Rifaldi','3188327262',2,'L'),
            ('Yustina Yolanda','3186880644',2,'P'),
            ('Agatha Marsyana Jiku','3171491559',3,'P'),
            ('Agustina Asriyani','3168920369',3,'P'),
            ('Agustin Triyani Leda','3176293343',3,'P'),
            ('Agustinus Alviano','3177276312',3,'L'),
            ('Alexander David Nuwa','3179086593',3,'L'),
            ('Alfredo Juan Wakor','3170047438',3,'L'),
            ('Anastasya Dua Nurak','3160969912',3,'P'),
            ('Auliana Anggreni','3161269389',3,'P'),
            ('Elisabeth Grisela Dale','3177788913',3,'P'),
            ('Elisabeth Revalina Suku','3169594150',3,'P'),
            ('Firlin Vernita Gonyi','3178157602',3,'P'),
            ('Jean Vianney Gavra Sadipun','3167656326',3,'L'),
            ('Maria Nona Melan','3174327625',3,'P'),
            ('Martina Amora','3176641585',3,'P'),
            ('Theresia Claraditysya','3177075574',3,'P'),
            ('Yosefa Claudya Putri','3172133875',3,'P'),
            ('Yoseph Alfares Ngara','3178581326',3,'L'),
            ('Adventya Anjelica Alexandra','3168787948',4,'P'),
            ('Agustino Rafatar Keytimu','0158138735',4,'L'),
            ('Angelica Boanerges Hitong','3163887711',4,'P'),
            ('Antonio Alvaro Kameng','3160521092',4,'L'),
            ('Apolonia Magdalena Doda','3150028079',4,'P'),
            ('Aurelia Claudia Imelda','0149548026',4,'P'),
            ('Bernard Aquero Nuka','3162918700',4,'L'),
            ('Christina Angelica','3165970282',4,'P'),
            ('Elisabeth Natalia Destianti','3159749889',4,'P'),
            ('Faishal Sawa Badey','3159938441',4,'L'),
            ('Febiano Alvino','3160787632',4,'L'),
            ('Fransesco Morgan','3162054193',4,'L'),
            ('Grasela Putri Mentari','3165719213',4,'P'),
            ('Grimialdo Leonel Nong','3154014987',4,'L'),
            ('Katarina Aurelia Ale Bell','3164645016',4,'P'),
            ('Maria Oktavia','3152805164',4,'P'),
            ('Stefanus Alexander','3168770566',4,'L'),
            ('Theresia Anjelina Mahing','3158041736',4,'P'),
            ('Theresia Ferlina','3169416537',4,'P'),
            ('Advenia Prisila Leda','3144235007',5,'P'),
            ('Alexander Sesa','0133181372',5,'L'),
            ('Anggelica Beatrice Clara','0141912045',5,'P'),
            ('Antonio Edwar Fao','3155144708',5,'L'),
            ('Catharina Carlina Triwanda','0149297213',5,'P'),
            ('Chatrina Kenisha','0157418407',5,'P'),
            ('Cornellia Gracella Septyandini','3141885686',5,'P'),
            ('Emanuel Natalino Febryan','3142824649',5,'L'),
            ('Feliksio De Vandra','3156736200',5,'L'),
            ('Fransischo Chelvino','0152384870',5,'L'),
            ('Gabriela Misela Putri','0156044118',5,'P'),
            ('Gabrielo Gibran Antoni','0159891722',5,'L'),
            ('Junior Ronal Jeremias','0156878754',5,'L'),
            ('Katarina Samanta Klara','0154925999',5,'P'),
            ('Margaretha Salsa Christine','3157444741',5,'P'),
            ('Maria Nona Vemi','3153020836',5,'P'),
            ('Sebastianus Andriano','0148801977',5,'L'),
            ('Simon Agustinus Suban Wato','0143658569',5,'L'),
            ('Yohana Marsha Ana','3141620607',5,'P'),
            ('Yosef Oktafianus','3154851476',5,'L'),
            ('Ages Charisa Andini','3143483085',6,'P'),
            ('Ambrosius Marvelino Alexis','0148233331',6,'L'),
            ('Brigita Janeta Bully','0124713361',6,'P'),
            ('Fransiska Avariella Latisha','3142782126',6,'P'),
            ('Gabrielo Apriliano Nong Yani','0146425605',6,'L'),
            ('Kristian Alexandro','3127211687',6,'L'),
            ('Lidvina Chatarina Alviani','3147504872',6,'P'),
            ('Maria Aprifania Lirong','0143296000',6,'P'),
            ('Maria Febiana Caritas','0142383053',6,'P'),
            ('Maria Nona Kesi','0148513539',6,'P'),
            ('Maria Yunita Nona Rindi','3137352433',6,'P'),
            ('Oktavia Yuliana Margareta','3121104868',6,'P'),
            ('Oktavianus Rivaldi','0136972774',6,'L'),
            ('Sebastianus Irfvan','3148909171',6,'L'),
            ('Yasinta Claritha Arisanti','0149222079',6,'P'),
        ]
        for row in siswa_data:
            c.execute("INSERT INTO siswa (nama,nisn,kelas_id,jenis_kelamin) VALUES (?,?,?,?)", row)

    db.commit(); db.close()
    print("Database siap.")

# ── Auth Decorator ─────────────────────────────────────────
def login_required(role=None):
    def dec(f):
        @wraps(f)
        def wrap(*a, **kw):
            if 'user_id' not in session:
                flash('Silakan login terlebih dahulu.', 'warning')
                return redirect(url_for('login'))
            if role and session.get('role') != role:
                flash('Akses ditolak.', 'danger')
                return redirect(url_for('dashboard'))
            return f(*a, **kw)
        return wrap
    return dec

@app.context_processor
def ctx():
    return {'now': datetime.now(), 'today': str(date.today())}

# =============================================================
# AUTH
# =============================================================
@app.route('/')
def index():
    return redirect(url_for('dashboard') if 'user_id' in session else url_for('login'))

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        uname = request.form.get('username','').strip()
        pwd   = request.form.get('password','').strip()
        role  = request.form.get('role','').strip()

        if role == 'admin':
            u = query("SELECT * FROM admin WHERE username=? AND password=?", (uname,pwd), one=True)
            if u:
                session.update(user_id=u['id'], username=u['username'],
                               nama=u['nama'] or 'Administrator', role='admin')
                return redirect(url_for('dashboard_admin'))

        elif role == 'walikelas':
            u = query("SELECT * FROM guru WHERE username=? AND password=? AND role='walikelas'",
                      (uname,pwd), one=True)
            if u:
                session.update(user_id=u['id'], username=u['username'],
                               nama=u['nama'], role='walikelas',
                               kelas_id=u['kelas_id'], jabatan=u['jabatan'] or 'Wali Kelas')
                return redirect(url_for('dashboard_walikelas'))

        elif role == 'kepsek':
            u = query("SELECT * FROM guru WHERE username=? AND password=? AND role='kepsek'",
                      (uname,pwd), one=True)
            if u:
                session.update(user_id=u['id'], username=u['username'],
                               nama=u['nama'], role='kepsek',
                               jabatan=u['jabatan'] or 'Kepala Sekolah')
                return redirect(url_for('dashboard_kepsek'))

        flash('Username, password, atau role tidak valid.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required()
def dashboard():
    r = session.get('role')
    if r == 'admin':     return redirect(url_for('dashboard_admin'))
    if r == 'walikelas': return redirect(url_for('dashboard_walikelas'))
    if r == 'kepsek':    return redirect(url_for('dashboard_kepsek'))
    return redirect(url_for('login'))

# =============================================================
# ADMIN
# =============================================================
@app.route('/admin/dashboard')
@login_required('admin')
def dashboard_admin():
    stats = {
        'siswa':   query("SELECT COUNT(*) c FROM siswa",   one=True)['c'],
        'kelas':   query("SELECT COUNT(*) c FROM kelas",   one=True)['c'],
        'guru':    query("SELECT COUNT(*) c FROM guru WHERE role='walikelas'", one=True)['c'],
        'absensi': query("SELECT COUNT(*) c FROM absensi WHERE tanggal=?",
                         (str(date.today()),), one=True)['c'],
    }
    rekap_week = query("""
        SELECT tanggal, status, COUNT(*) n FROM absensi
        WHERE tanggal >= date('now','-6 days')
        GROUP BY tanggal, status ORDER BY tanggal
    """)
    return render_template('dashboard_admin.html', stats=stats, rekap_week=rekap_week)

# ── Siswa ──────────────────────────────────────────────────
@app.route('/admin/siswa')
@login_required('admin')
def admin_siswa():
    kf     = request.args.get('kelas_id','')
    search = request.args.get('q','').strip()
    jk     = request.args.get('jk','')
    sql    = """SELECT s.*,k.nama kelas_nama FROM siswa s
                JOIN kelas k ON s.kelas_id=k.id WHERE 1=1"""
    params = []
    if kf:     sql += " AND s.kelas_id=?";                      params.append(kf)
    if search: sql += " AND (s.nama LIKE ? OR s.nisn LIKE ?)";  params += [f'%{search}%']*2
    if jk:     sql += " AND s.jenis_kelamin=?";                 params.append(jk)
    sql += " ORDER BY k.nama, s.nama"
    siswa_list = query(sql, params)
    kelas_list = query("SELECT * FROM kelas ORDER BY CAST(tingkat AS INT)")
    return render_template('admin_siswa.html', siswa_list=siswa_list,
                           kelas_list=kelas_list, kelas_filter=kf, search=search, jk=jk)

@app.route('/admin/siswa/tambah', methods=['POST'])
@login_required('admin')
def admin_siswa_tambah():
    nama = request.form.get('nama','').strip()
    nisn = request.form.get('nisn','').strip()
    kid  = request.form.get('kelas_id')
    jkel = request.form.get('jenis_kelamin','L')
    almt = request.form.get('alamat','').strip()
    if nama and kid:
        try:
            execute("INSERT INTO siswa (nama,nisn,kelas_id,jenis_kelamin,alamat) VALUES (?,?,?,?,?)",
                    (nama, nisn or None, kid, jkel, almt))
            flash(f'Siswa "{nama}" berhasil ditambahkan.', 'success')
        except Exception as e:
            flash(f'Gagal: {e}', 'danger')
    else:
        flash('Nama dan kelas wajib diisi.', 'warning')
    return redirect(url_for('admin_siswa'))

@app.route('/admin/siswa/edit/<int:id>', methods=['POST'])
@login_required('admin')
def admin_siswa_edit(id):
    execute("UPDATE siswa SET nama=?,nisn=?,kelas_id=?,jenis_kelamin=?,alamat=? WHERE id=?",
            (request.form.get('nama'), request.form.get('nisn') or None,
             request.form.get('kelas_id'), request.form.get('jenis_kelamin','L'),
             request.form.get('alamat',''), id))
    flash('Data siswa diperbarui.', 'success')
    return redirect(url_for('admin_siswa'))

@app.route('/admin/siswa/hapus/<int:id>')
@login_required('admin')
def admin_siswa_hapus(id):
    execute("DELETE FROM siswa WHERE id=?", (id,))
    flash('Siswa berhasil dihapus.', 'success')
    return redirect(url_for('admin_siswa'))

# ── Kelas ──────────────────────────────────────────────────
@app.route('/admin/kelas')
@login_required('admin')
def admin_kelas():
    kelas_list = query("""SELECT k.*,COUNT(s.id) jml FROM kelas k
        LEFT JOIN siswa s ON k.id=s.kelas_id GROUP BY k.id
        ORDER BY CAST(k.tingkat AS INT)""")
    return render_template('admin_kelas.html', kelas_list=kelas_list)

@app.route('/admin/kelas/tambah', methods=['POST'])
@login_required('admin')
def admin_kelas_tambah():
    nama    = request.form.get('nama','').strip()
    tingkat = request.form.get('tingkat','').strip()
    if nama and tingkat:
        try:
            execute("INSERT INTO kelas (nama,tingkat) VALUES (?,?)", (nama, tingkat))
            flash(f'Kelas "{nama}" ditambahkan.', 'success')
        except:
            flash('Nama kelas sudah ada.', 'danger')
    return redirect(url_for('admin_kelas'))

@app.route('/admin/kelas/edit/<int:id>', methods=['POST'])
@login_required('admin')
def admin_kelas_edit(id):
    execute("UPDATE kelas SET nama=?,tingkat=? WHERE id=?",
            (request.form.get('nama'), request.form.get('tingkat'), id))
    flash('Kelas diperbarui.', 'success')
    return redirect(url_for('admin_kelas'))

@app.route('/admin/kelas/hapus/<int:id>')
@login_required('admin')
def admin_kelas_hapus(id):
    execute("DELETE FROM kelas WHERE id=?", (id,))
    flash('Kelas dihapus.', 'success')
    return redirect(url_for('admin_kelas'))

# ── Guru ───────────────────────────────────────────────────
@app.route('/admin/guru')
@login_required('admin')
def admin_guru():
    guru_list  = query("""SELECT g.*,k.nama kelas_nama FROM guru g
        LEFT JOIN kelas k ON g.kelas_id=k.id ORDER BY g.role,g.nama""")
    kelas_list = query("SELECT * FROM kelas ORDER BY CAST(tingkat AS INT)")
    return render_template('admin_guru.html', guru_list=guru_list, kelas_list=kelas_list)

@app.route('/admin/guru/tambah', methods=['POST'])
@login_required('admin')
def admin_guru_tambah():
    nama    = request.form.get('nama','').strip()
    nip     = request.form.get('nip','').strip() or None
    jabatan = request.form.get('jabatan','').strip()
    uname   = request.form.get('username','').strip()
    pwd     = request.form.get('password','').strip()
    role    = request.form.get('role','walikelas')
    kid     = request.form.get('kelas_id') or None
    if nama and uname and pwd:
        try:
            execute("INSERT INTO guru (nama,nip,jabatan,username,password,role,kelas_id) VALUES (?,?,?,?,?,?,?)",
                    (nama,nip,jabatan,uname,pwd,role,kid))
            flash(f'Guru "{nama}" ditambahkan.', 'success')
        except Exception as e:
            flash(f'Gagal: {e}', 'danger')
    return redirect(url_for('admin_guru'))

@app.route('/admin/guru/edit/<int:id>', methods=['POST'])
@login_required('admin')
def admin_guru_edit(id):
    execute("UPDATE guru SET nama=?,nip=?,jabatan=?,kelas_id=? WHERE id=?",
            (request.form.get('nama'), request.form.get('nip') or None,
             request.form.get('jabatan'), request.form.get('kelas_id') or None, id))
    flash('Data guru diperbarui.', 'success')
    return redirect(url_for('admin_guru'))

@app.route('/admin/guru/hapus/<int:id>')
@login_required('admin')
def admin_guru_hapus(id):
    execute("DELETE FROM guru WHERE id=?", (id,))
    flash('Guru dihapus.', 'success')
    return redirect(url_for('admin_guru'))

# ── Absensi Admin ──────────────────────────────────────────
@app.route('/admin/absensi')
@login_required('admin')
def admin_absensi():
    tgl = request.args.get('tanggal', str(date.today()))
    kid = request.args.get('kelas_id','')
    sql = """SELECT a.*,s.nama sn,k.nama kn,g.nama gn FROM absensi a
             JOIN siswa s ON a.siswa_id=s.id
             JOIN kelas k ON s.kelas_id=k.id
             LEFT JOIN guru g ON a.guru_id=g.id
             WHERE a.tanggal=?"""
    params = [tgl]
    if kid: sql += " AND k.id=?"; params.append(kid)
    sql += " ORDER BY k.nama,s.nama"
    absensi_list = query(sql, params)
    kelas_list   = query("SELECT * FROM kelas ORDER BY CAST(tingkat AS INT)")
    return render_template('admin_absensi.html', absensi_list=absensi_list,
                           kelas_list=kelas_list, tgl=tgl, kid=kid)

@app.route('/admin/absensi/edit/<int:id>', methods=['POST'])
@login_required('admin')
def admin_absensi_edit(id):
    st = request.form.get('status')
    if st in ('Hadir','Izin','Sakit','Alfa'):
        execute("UPDATE absensi SET status=? WHERE id=?", (st, id))
        flash('Status absensi diperbarui.', 'success')
    return redirect(request.referrer or url_for('admin_absensi'))

@app.route('/admin/absensi/hapus/<int:id>')
@login_required('admin')
def admin_absensi_hapus(id):
    execute("DELETE FROM absensi WHERE id=?", (id,))
    flash('Absensi dihapus.', 'success')
    return redirect(request.referrer or url_for('admin_absensi'))

@app.route('/admin/absensi/export-csv')
@login_required('admin')
def admin_export():
    tgl = request.args.get('tanggal', str(date.today()))
    kid = request.args.get('kelas_id','')
    sql = """SELECT a.tanggal,s.nama,s.nisn,k.nama,a.status,g.nama
             FROM absensi a JOIN siswa s ON a.siswa_id=s.id
             JOIN kelas k ON s.kelas_id=k.id LEFT JOIN guru g ON a.guru_id=g.id
             WHERE a.tanggal=?"""
    p = [tgl]
    if kid: sql += " AND k.id=?"; p.append(kid)
    rows = query(sql, p)
    out  = io.StringIO()
    w    = csv.writer(out)
    w.writerow(['Tanggal','Nama Siswa','NISN','Kelas','Status','Wali Kelas'])
    for r in rows: w.writerow(list(r))
    out.seek(0)
    return Response(out.getvalue(), mimetype='text/csv',
                    headers={'Content-Disposition': f'attachment;filename=absensi_{tgl}.csv'})

@app.route('/admin/absensi/export-word')
@login_required('admin')
def admin_export_word():
    tgl = request.args.get('tanggal', str(date.today()))
    kid = request.args.get('kelas_id','')
    sql = """SELECT a.*,s.nama sn,k.nama kn,g.nama gn FROM absensi a
             JOIN siswa s ON a.siswa_id=s.id
             JOIN kelas k ON s.kelas_id=k.id
             LEFT JOIN guru g ON a.guru_id=g.id
             WHERE a.tanggal=?"""
    params = [tgl]
    if kid: sql += " AND k.id=?"; params.append(kid)
    sql += " ORDER BY k.nama,s.nama"
    rows = query(sql, params)
    return _make_absensi_word(rows, f'Rekap Absensi Harian — {tgl}', f'absensi_{tgl}.docx')

# =============================================================
# WALI KELAS
# =============================================================
@app.route('/walikelas/dashboard')
@login_required('walikelas')
def dashboard_walikelas():
    kid        = session.get('kelas_id')
    kelas      = query("SELECT * FROM kelas WHERE id=?", (kid,), one=True)
    today      = str(date.today())
    siswa_list = query("SELECT * FROM siswa WHERE kelas_id=? ORDER BY nama", (kid,))
    stats      = query("""SELECT status,COUNT(*) n FROM absensi
        WHERE tanggal=? AND siswa_id IN (SELECT id FROM siswa WHERE kelas_id=?)
        GROUP BY status""", (today, kid))
    absen_ids  = set(r['siswa_id'] for r in query(
        "SELECT siswa_id FROM absensi WHERE tanggal=? AND siswa_id IN "
        "(SELECT id FROM siswa WHERE kelas_id=?)", (today, kid)))
    return render_template('dashboard_walikelas.html', kelas=kelas,
                           siswa_list=siswa_list, stats=stats, today=today,
                           absen_ids=absen_ids)

@app.route('/walikelas/absensi', methods=['GET','POST'])
@login_required('walikelas')
def input_absensi():
    kid        = session.get('kelas_id')
    kelas      = query("SELECT * FROM kelas WHERE id=?", (kid,), one=True)
    siswa_list = query("SELECT * FROM siswa WHERE kelas_id=? ORDER BY nama", (kid,))
    if request.method == 'POST':
        tgl = request.form.get('tanggal')
        gid = session.get('user_id')
        ok  = err = 0
        for s in siswa_list:
            st = request.form.get(f'status_{s["id"]}')
            if st:
                try:
                    execute("INSERT OR REPLACE INTO absensi (siswa_id,tanggal,status,guru_id) VALUES (?,?,?,?)",
                            (s['id'], tgl, st, gid)); ok += 1
                except: err += 1
        flash(f'Tersimpan {ok} siswa.' + (f' Gagal: {err}.' if err else ''), 'success')
        return redirect(url_for('lihat_absensi'))
    today    = str(date.today())
    existing = {r['siswa_id']: r['status'] for r in query(
        "SELECT siswa_id,status FROM absensi WHERE tanggal=? AND siswa_id IN "
        "(SELECT id FROM siswa WHERE kelas_id=?)", (today, kid))}
    return render_template('absensi.html', kelas=kelas, siswa_list=siswa_list,
                           today=today, existing=existing)

@app.route('/walikelas/lihat-absensi')
@login_required('walikelas')
def lihat_absensi():
    kid          = session.get('kelas_id')
    kelas        = query("SELECT * FROM kelas WHERE id=?", (kid,), one=True)
    tgl          = request.args.get('tanggal', str(date.today()))
    absensi_list = query("""SELECT a.*,s.nama sn FROM absensi a
        JOIN siswa s ON a.siswa_id=s.id
        WHERE s.kelas_id=? AND a.tanggal=? ORDER BY s.nama""", (kid, tgl))
    return render_template('lihat_absensi.html', kelas=kelas,
                           absensi_list=absensi_list, tgl=tgl)

@app.route('/walikelas/lihat-absensi/export-word')
@login_required('walikelas')
def export_absensi_word():
    kid          = session.get('kelas_id')
    kelas        = query("SELECT * FROM kelas WHERE id=?", (kid,), one=True)
    tgl          = request.args.get('tanggal', str(date.today()))
    absensi_list = query("""SELECT a.*,s.nama sn FROM absensi a
        JOIN siswa s ON a.siswa_id=s.id
        WHERE s.kelas_id=? AND a.tanggal=? ORDER BY s.nama""", (kid, tgl))
    rows = [{'sn': r['sn'], 'kn': kelas['nama'], 'gn': session.get('nama',''), 'status': r['status']}
            for r in absensi_list]
    return _make_absensi_word(rows, f'Absensi {kelas["nama"]} — {tgl}',
                              f'absensi_{kelas["nama"]}_{tgl}.docx')

@app.route('/walikelas/rekap-siswa/<int:sid>')
@login_required('walikelas')
def rekap_siswa(sid):
    kid   = session.get('kelas_id')
    siswa = query("SELECT s.*,k.nama kn FROM siswa s JOIN kelas k ON s.kelas_id=k.id "
                  "WHERE s.id=? AND s.kelas_id=?", (sid, kid), one=True)
    if not siswa:
        flash('Siswa tidak ditemukan.', 'danger')
        return redirect(url_for('dashboard_walikelas'))
    riwayat = query("SELECT * FROM absensi WHERE siswa_id=? ORDER BY tanggal DESC", (sid,))
    stats   = {s: sum(1 for r in riwayat if r['status']==s)
               for s in ('Hadir','Izin','Sakit','Alfa')}
    return render_template('rekap_siswa.html', siswa=siswa, riwayat=riwayat, stats=stats)

@app.route('/walikelas/rekap-siswa/<int:sid>/export-word')
@login_required('walikelas')
def rekap_siswa_word(sid):
    kid   = session.get('kelas_id')
    siswa = query("SELECT s.*,k.nama kn FROM siswa s JOIN kelas k ON s.kelas_id=k.id "
                  "WHERE s.id=? AND s.kelas_id=?", (sid, kid), one=True)
    if not siswa:
        flash('Siswa tidak ditemukan.', 'danger')
        return redirect(url_for('dashboard_walikelas'))
    riwayat = query("SELECT * FROM absensi WHERE siswa_id=? ORDER BY tanggal DESC", (sid,))
    stats   = {s: sum(1 for r in riwayat if r['status']==s)
               for s in ('Hadir','Izin','Sakit','Alfa')}
    total   = sum(stats.values())
    pct     = round(stats['Hadir']/total*100, 1) if total else 0
    return _make_rekap_word(siswa, riwayat, stats, pct, session.get('nama',''))

# =============================================================
# KEPALA SEKOLAH
# =============================================================
@app.route('/kepsek/dashboard')
@login_required('kepsek')
def dashboard_kepsek():
    stats = {
        'siswa':         query("SELECT COUNT(*) c FROM siswa", one=True)['c'],
        'kelas':         query("SELECT COUNT(*) c FROM kelas", one=True)['c'],
        'guru':          query("SELECT COUNT(*) c FROM guru WHERE role='walikelas'", one=True)['c'],
        'total_absensi': query("SELECT COUNT(*) c FROM absensi", one=True)['c'],
    }
    rekap        = query("""SELECT tanggal,status,COUNT(*) n FROM absensi
        WHERE tanggal>=date('now','-7 days') GROUP BY tanggal,status ORDER BY tanggal DESC""")
    absensi_hari = query("""SELECT status,COUNT(*) n FROM absensi WHERE tanggal=?
        GROUP BY status""", (str(date.today()),))
    return render_template('dashboard_kepsek.html', stats=stats, rekap=rekap,
                           absensi_hari=absensi_hari)

@app.route('/kepsek/laporan')
@login_required('kepsek')
def laporan():
    jenis = request.args.get('jenis', 'absensi')
    data  = {}
    if jenis == 'absensi':
        bulan = request.args.get('bulan', datetime.now().strftime('%Y-%m'))
        data['absensi'] = query("""SELECT a.tanggal,s.nama sn,k.nama kn,a.status
            FROM absensi a JOIN siswa s ON a.siswa_id=s.id JOIN kelas k ON s.kelas_id=k.id
            WHERE strftime('%Y-%m',a.tanggal)=? ORDER BY a.tanggal DESC,k.nama,s.nama""", (bulan,))
        data['rekap']   = query("""SELECT status,COUNT(*) n FROM absensi
            WHERE strftime('%Y-%m',tanggal)=? GROUP BY status""", (bulan,))
        data['bulan']   = bulan
    elif jenis == 'siswa':
        data['siswa'] = query("""SELECT s.*,k.nama kn,
            SUM(CASE WHEN a.status='Hadir' THEN 1 ELSE 0 END) hadir,
            SUM(CASE WHEN a.status='Izin'  THEN 1 ELSE 0 END) izin,
            SUM(CASE WHEN a.status='Sakit' THEN 1 ELSE 0 END) sakit,
            SUM(CASE WHEN a.status='Alfa'  THEN 1 ELSE 0 END) alfa,
            COUNT(a.id) total
            FROM siswa s JOIN kelas k ON s.kelas_id=k.id
            LEFT JOIN absensi a ON s.id=a.siswa_id
            GROUP BY s.id ORDER BY k.nama,s.nama""")
    elif jenis == 'guru':
        data['guru'] = query("""SELECT g.*,k.nama kn FROM guru g
            LEFT JOIN kelas k ON g.kelas_id=k.id ORDER BY g.role,g.nama""")
    return render_template('laporan.html', jenis=jenis, data=data)

@app.route('/kepsek/laporan/export-csv')
@login_required('kepsek')
def kepsek_export():
    bulan = request.args.get('bulan', datetime.now().strftime('%Y-%m'))
    rows  = query("""SELECT a.tanggal,s.nama,s.nisn,k.nama,a.status FROM absensi a
        JOIN siswa s ON a.siswa_id=s.id JOIN kelas k ON s.kelas_id=k.id
        WHERE strftime('%Y-%m',a.tanggal)=? ORDER BY a.tanggal,k.nama,s.nama""", (bulan,))
    out   = io.StringIO()
    w     = csv.writer(out)
    w.writerow(['Tanggal','Nama Siswa','NISN','Kelas','Status'])
    for r in rows: w.writerow(list(r))
    out.seek(0)
    return Response(out.getvalue(), mimetype='text/csv',
                    headers={'Content-Disposition': f'attachment;filename=laporan_{bulan}.csv'})

@app.route('/kepsek/laporan/export-word')
@login_required('kepsek')
def kepsek_export_word():
    jenis = request.args.get('jenis', 'absensi')
    bulan = request.args.get('bulan', datetime.now().strftime('%Y-%m'))
    nama  = session.get('nama','Kepala Sekolah')

    if jenis == 'absensi':
        rows = query("""SELECT a.tanggal,s.nama,s.nisn,k.nama,a.status FROM absensi a
            JOIN siswa s ON a.siswa_id=s.id JOIN kelas k ON s.kelas_id=k.id
            WHERE strftime('%Y-%m',a.tanggal)=? ORDER BY a.tanggal,k.nama,s.nama""", (bulan,))
        return _make_laporan_absensi_word(rows, bulan, nama)

    elif jenis == 'siswa':
        rows = query("""SELECT s.nama,s.nisn,s.jenis_kelamin,k.nama,
            SUM(CASE WHEN a.status='Hadir' THEN 1 ELSE 0 END),
            SUM(CASE WHEN a.status='Izin'  THEN 1 ELSE 0 END),
            SUM(CASE WHEN a.status='Sakit' THEN 1 ELSE 0 END),
            SUM(CASE WHEN a.status='Alfa'  THEN 1 ELSE 0 END),
            COUNT(a.id)
            FROM siswa s JOIN kelas k ON s.kelas_id=k.id
            LEFT JOIN absensi a ON s.id=a.siswa_id
            GROUP BY s.id ORDER BY k.nama,s.nama""")
        return _make_laporan_siswa_word(rows, nama)

    else:  # guru
        rows = query("""SELECT g.nama,g.nip,g.jabatan,g.username,g.role,k.nama
            FROM guru g LEFT JOIN kelas k ON g.kelas_id=k.id ORDER BY g.role,g.nama""")
        return _make_laporan_guru_word(rows, nama)

@app.route('/kepsek/profil', methods=['GET','POST'])
@login_required('kepsek')
def profil_kepsek():
    if request.method == 'POST':
        nama    = request.form.get('nama','').strip()
        jabatan = request.form.get('jabatan','').strip()
        if nama:
            execute("UPDATE guru SET nama=?,jabatan=? WHERE id=?",
                    (nama, jabatan or 'Kepala Sekolah', session.get('user_id')))
            session['nama']    = nama
            session['jabatan'] = jabatan or 'Kepala Sekolah'
            flash('Profil berhasil diperbarui.', 'success')
        return redirect(url_for('profil_kepsek'))
    guru = query("SELECT * FROM guru WHERE id=?", (session.get('user_id'),), one=True)
    return render_template('profil_kepsek.html', guru=guru)

# =============================================================
# SHARED
# =============================================================
@app.route('/ganti-password', methods=['GET','POST'])
@login_required()
def ganti_password():
    if request.method == 'POST':
        lama  = request.form.get('lama','').strip()
        baru  = request.form.get('baru','').strip()
        ulang = request.form.get('ulang','').strip()
        if baru != ulang:
            flash('Konfirmasi password tidak cocok.', 'danger')
            return redirect(url_for('ganti_password'))
        if len(baru) < 6:
            flash('Password minimal 6 karakter.', 'warning')
            return redirect(url_for('ganti_password'))
        role = session.get('role')
        uid  = session.get('user_id')
        if role == 'admin':
            u = query("SELECT * FROM admin WHERE id=? AND password=?", (uid, lama), one=True)
            if not u:
                flash('Password lama salah.', 'danger')
                return redirect(url_for('ganti_password'))
            execute("UPDATE admin SET password=? WHERE id=?", (baru, uid))
        else:
            u = query("SELECT * FROM guru WHERE id=? AND password=?", (uid, lama), one=True)
            if not u:
                flash('Password lama salah.', 'danger')
                return redirect(url_for('ganti_password'))
            execute("UPDATE guru SET password=? WHERE id=?", (baru, uid))
        flash('Password berhasil diubah. Silakan login kembali.', 'success')
        return redirect(url_for('logout'))
    return render_template('ganti_password.html')

# ── Error handlers ─────────────────────────────────────────
@app.errorhandler(404)
def err404(e): return render_template('error.html', kode=404, msg='Halaman tidak ditemukan.'), 404
@app.errorhandler(500)
def err500(e): return render_template('error.html', kode=500, msg='Kesalahan server.'), 500

# =============================================================
# WORD EXPORT HELPERS
# =============================================================
try:
    from docx import Document as DocxDocument
    from docx.shared import Pt, Cm, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    DOCX_OK = True
except ImportError:
    DOCX_OK = False

def _docx_not_installed():
    flash('python-docx belum terinstall. Jalankan: pip install python-docx', 'danger')
    return redirect(request.referrer or url_for('dashboard'))

def _set_cell_bg(cell, hex_color):
    tc   = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd  = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), hex_color)
    tcPr.append(shd)

def _new_doc(title, subtitle=''):
    doc     = DocxDocument()
    section = doc.sections[0]
    section.page_width    = Cm(21)
    section.page_height   = Cm(29.7)
    section.top_margin    = Cm(2)
    section.bottom_margin = Cm(2)
    section.left_margin   = Cm(2.5)
    section.right_margin  = Cm(2.5)
    # Header
    p1 = doc.add_paragraph()
    p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p1.add_run('SISTEM ABSENSI SEKOLAH')
    r1.bold = True; r1.font.size = Pt(14)
    r1.font.color.rgb = RGBColor(0x1e,0x40,0xaf)
    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.add_run('─' * 55)
    p3 = doc.add_paragraph()
    p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r3 = p3.add_run(title); r3.bold = True; r3.font.size = Pt(12)
    if subtitle:
        p4 = doc.add_paragraph()
        p4.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p4.add_run(subtitle).font.size = Pt(10)
    doc.add_paragraph()
    return doc

def _add_hdr(table, headers, bg='1E40AF'):
    row = table.rows[0]
    for i, h in enumerate(headers):
        if i >= len(row.cells): break
        c = row.cells[i]; c.text = ''
        p = c.paragraphs[0]
        r = p.add_run(h); r.bold = True; r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(0xff,0xff,0xff)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _set_cell_bg(c, bg)

def _set_widths(table, widths_cm):
    for row in table.rows:
        for i, cell in enumerate(row.cells):
            if i < len(widths_cm):
                cell.width = Cm(widths_cm[i])

def _docx_resp(doc, fname):
    buf = io.BytesIO()
    doc.save(buf); buf.seek(0)
    return Response(buf.getvalue(),
        mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        headers={'Content-Disposition': f'attachment; filename={fname}'})

STATUS_BG = {'Hadir':'D1FAE5','Izin':'FEF3C7','Sakit':'E0F2FE','Alfa':'FEE2E2'}

def _make_absensi_word(rows, title, fname):
    if not DOCX_OK: return _docx_not_installed()
    doc = _new_doc(title)
    stat_map = {'Hadir':0,'Izin':0,'Sakit':0,'Alfa':0}
    for r in rows:
        st = r['status'] if hasattr(r,'keys') else r[4]
        if st in stat_map: stat_map[st] += 1
    p = doc.add_paragraph()
    for st, n in stat_map.items(): p.add_run(f'  {st}: {n}  ')
    doc.add_paragraph()
    headers = ['No','Nama Siswa','Kelas','Status','Wali Kelas']
    widths  = [0.8, 6, 2.5, 2, 3.2]
    tbl = doc.add_table(rows=1, cols=5); tbl.style = 'Table Grid'
    _add_hdr(tbl, headers); _set_widths(tbl, widths)
    for i, r in enumerate(rows, 1):
        if hasattr(r, 'keys'):
            vals = [str(i), r['sn'], r.get('kn','-'), r['status'], r.get('gn','-') or '-']
        else:
            vals = [str(i)] + list(r)
        row = tbl.add_row()
        for j, val in enumerate(vals):
            c = row.cells[j]; c.text = str(val)
            c.paragraphs[0].runs[0].font.size = Pt(9)
            if j == 3: _set_cell_bg(c, STATUS_BG.get(str(val),'FFFFFF'))
            if j == 0: c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph()
    p = doc.add_paragraph(f'Dicetak: {datetime.now().strftime("%d %B %Y, %H:%M")}')
    p.runs[0].font.size = Pt(8)
    return _docx_resp(doc, fname)

def _make_rekap_word(siswa, riwayat, stats, pct, wali_nama):
    if not DOCX_OK: return _docx_not_installed()
    doc = _new_doc('REKAP KEHADIRAN SISWA',
                   f'{siswa["nama"]}  |  {siswa["kn"]}  |  NISN: {siswa["nisn"] or "-"}')
    p = doc.add_paragraph()
    for st, n in stats.items(): p.add_run(f'  {st}: {n}  ')
    rp = doc.add_paragraph(f'Persentase Kehadiran: {pct}%')
    rp.runs[0].bold = True; doc.add_paragraph()
    headers = ['No','Tanggal','Status']
    widths  = [0.8, 5, 3]
    tbl = doc.add_table(rows=1, cols=3); tbl.style = 'Table Grid'
    _add_hdr(tbl, headers); _set_widths(tbl, widths)
    for i, r in enumerate(riwayat, 1):
        row  = tbl.add_row()
        vals = [str(i), r['tanggal'], r['status']]
        for j, val in enumerate(vals):
            c = row.cells[j]; c.text = val
            c.paragraphs[0].runs[0].font.size = Pt(9)
            if j == 2: _set_cell_bg(c, STATUS_BG.get(val,'FFFFFF'))
            if j == 0: c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph()
    p = doc.add_paragraph(f'Wali Kelas: {wali_nama}  |  Dicetak: {datetime.now().strftime("%d %B %Y, %H:%M")}')
    p.runs[0].font.size = Pt(8)
    return _docx_resp(doc, f'rekap_{siswa["nama"].replace(" ","_")}.docx')

def _make_laporan_absensi_word(rows, bulan, nama):
    if not DOCX_OK: return _docx_not_installed()
    doc = _new_doc('LAPORAN ABSENSI BULANAN', f'Bulan: {bulan}  |  {nama}')
    headers = ['No','Tanggal','Nama Siswa','NISN','Kelas','Status']
    widths  = [0.7, 2.3, 4.5, 2.5, 2, 2]
    tbl = doc.add_table(rows=1, cols=6); tbl.style = 'Table Grid'
    _add_hdr(tbl, headers); _set_widths(tbl, widths)
    for i, r in enumerate(rows, 1):
        row  = tbl.add_row()
        vals = [str(i), r[0], r[1], r[2] or '-', r[3], r[4]]
        for j, val in enumerate(vals):
            c = row.cells[j]; c.text = str(val)
            c.paragraphs[0].runs[0].font.size = Pt(8)
            if j == 5: _set_cell_bg(c, STATUS_BG.get(val,'FFFFFF'))
            if j == 0: c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph()
    p = doc.add_paragraph(f'Dicetak oleh: {nama}  |  {datetime.now().strftime("%d %B %Y, %H:%M")}')
    p.runs[0].font.size = Pt(8)
    return _docx_resp(doc, f'laporan_absensi_{bulan}.docx')

def _make_laporan_siswa_word(rows, nama):
    if not DOCX_OK: return _docx_not_installed()
    doc = _new_doc('LAPORAN KEHADIRAN SISWA', nama)
    headers = ['No','Nama','NISN','JK','Kelas','Hadir','Izin','Sakit','Alfa','Total']
    widths  = [0.6, 4, 2.3, 0.8, 1.8, 1, 1, 1, 1, 1]
    tbl = doc.add_table(rows=1, cols=10); tbl.style = 'Table Grid'
    _add_hdr(tbl, headers); _set_widths(tbl, widths)
    for i, r in enumerate(rows, 1):
        row  = tbl.add_row()
        vals = [str(i), r[0], r[1] or '-', r[2] or '-', r[3],
                str(r[4] or 0), str(r[5] or 0), str(r[6] or 0), str(r[7] or 0), str(r[8] or 0)]
        for j, val in enumerate(vals):
            c = row.cells[j]; c.text = val
            c.paragraphs[0].runs[0].font.size = Pt(8)
            if j != 1: c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph()
    p = doc.add_paragraph(f'Dicetak oleh: {nama}  |  {datetime.now().strftime("%d %B %Y, %H:%M")}')
    p.runs[0].font.size = Pt(8)
    return _docx_resp(doc, 'laporan_siswa.docx')

def _make_laporan_guru_word(rows, nama):
    if not DOCX_OK: return _docx_not_installed()
    doc = _new_doc('LAPORAN DATA GURU', nama)
    headers = ['No','Nama Guru','NIP','Jabatan','Username','Peran','Kelas Wali']
    widths  = [0.7, 3.5, 2.5, 3, 2.5, 2.5, 2]
    tbl = doc.add_table(rows=1, cols=7); tbl.style = 'Table Grid'
    _add_hdr(tbl, headers); _set_widths(tbl, widths)
    for i, r in enumerate(rows, 1):
        row  = tbl.add_row()
        role = 'Kepala Sekolah' if r[4]=='kepsek' else 'Wali Kelas'
        vals = [str(i), r[0], r[1] or '-', r[2] or '-', r[3], role, r[5] or '-']
        for j, val in enumerate(vals):
            c = row.cells[j]; c.text = val
            c.paragraphs[0].runs[0].font.size = Pt(9)
            if j == 0: c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph()
    p = doc.add_paragraph(f'Dicetak oleh: {nama}  |  {datetime.now().strftime("%d %B %Y, %H:%M")}')
    p.runs[0].font.size = Pt(8)
    return _docx_resp(doc, 'laporan_guru.docx')

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)
