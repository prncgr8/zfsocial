from flask import (Flask, render_template, request, redirect, url_for,
                   session, flash, jsonify, abort)
import sqlite3, hashlib, os, secrets, datetime, json, time
from functools import wraps

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(32))
# DB path — works on all platforms
_base = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(_base, 'zfsocial.db')
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ══════════════════════════════════════════════════════════════
#  DATABASE
# ══════════════════════════════════════════════════════════════
def db():
    c = sqlite3.connect(DB, timeout=30, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA synchronous=NORMAL")
    return c

def init_db():
    with db() as cx:
        cx.executescript("""
        PRAGMA foreign_keys = ON;

        /* ── USERS ── */
        CREATE TABLE IF NOT EXISTS users (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            username    TEXT    UNIQUE NOT NULL,
            email       TEXT    UNIQUE NOT NULL,
            password    TEXT    NOT NULL,
            fullname    TEXT    DEFAULT '',
            bio         TEXT    DEFAULT '',
            avatar      TEXT    DEFAULT '',
            cover       TEXT    DEFAULT '',
            location    TEXT    DEFAULT '',
            website     TEXT    DEFAULT '',
            gender      TEXT    DEFAULT '',
            dob         TEXT    DEFAULT '',
            is_admin    INTEGER DEFAULT 0,
            is_banned   INTEGER DEFAULT 0,
            is_verified INTEGER DEFAULT 0,
            points      INTEGER DEFAULT 100,
            rub_balance REAL    DEFAULT 0.0,
            ref_code    TEXT    UNIQUE,
            referred_by INTEGER,
            joined_at   TEXT    DEFAULT (datetime('now')),
            last_seen   TEXT    DEFAULT (datetime('now')),
            total_visits INTEGER DEFAULT 0,
            privacy     TEXT    DEFAULT 'public'
        );

        /* ── POSTS ── */
        CREATE TABLE IF NOT EXISTS posts (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            content     TEXT    DEFAULT '',
            image       TEXT    DEFAULT '',
            video       TEXT    DEFAULT '',
            post_type   TEXT    DEFAULT 'text',
            feeling     TEXT    DEFAULT '',
            location    TEXT    DEFAULT '',
            privacy     TEXT    DEFAULT 'public',
            created_at  TEXT    DEFAULT (datetime('now')),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        /* ── LIKES ── */
        CREATE TABLE IF NOT EXISTS likes (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            post_id     INTEGER NOT NULL,
            react_type  TEXT    DEFAULT 'like',
            created_at  TEXT    DEFAULT (datetime('now')),
            UNIQUE(user_id, post_id),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(post_id) REFERENCES posts(id) ON DELETE CASCADE
        );

        /* ── COMMENTS ── */
        CREATE TABLE IF NOT EXISTS comments (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            post_id     INTEGER NOT NULL,
            parent_id   INTEGER DEFAULT NULL,
            content     TEXT    NOT NULL,
            created_at  TEXT    DEFAULT (datetime('now')),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(post_id) REFERENCES posts(id) ON DELETE CASCADE
        );

        /* ── FRIENDS ── */
        CREATE TABLE IF NOT EXISTS friends (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_id   INTEGER NOT NULL,
            receiver_id INTEGER NOT NULL,
            status      TEXT    DEFAULT 'pending',
            created_at  TEXT    DEFAULT (datetime('now')),
            UNIQUE(sender_id, receiver_id),
            FOREIGN KEY(sender_id)   REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(receiver_id) REFERENCES users(id) ON DELETE CASCADE
        );

        /* ── FOLLOWS ── */
        CREATE TABLE IF NOT EXISTS follows (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            follower_id INTEGER NOT NULL,
            following_id INTEGER NOT NULL,
            created_at  TEXT    DEFAULT (datetime('now')),
            UNIQUE(follower_id, following_id),
            FOREIGN KEY(follower_id)  REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(following_id) REFERENCES users(id) ON DELETE CASCADE
        );

        /* ── MESSAGES ── */
        CREATE TABLE IF NOT EXISTS messages (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_id   INTEGER NOT NULL,
            receiver_id INTEGER NOT NULL,
            content     TEXT    NOT NULL,
            is_read     INTEGER DEFAULT 0,
            created_at  TEXT    DEFAULT (datetime('now')),
            FOREIGN KEY(sender_id)   REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(receiver_id) REFERENCES users(id) ON DELETE CASCADE
        );

        /* ── GROUPS ── */
        CREATE TABLE IF NOT EXISTS groups (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT    NOT NULL,
            description TEXT    DEFAULT '',
            cover       TEXT    DEFAULT '',
            privacy     TEXT    DEFAULT 'public',
            owner_id    INTEGER NOT NULL,
            created_at  TEXT    DEFAULT (datetime('now')),
            FOREIGN KEY(owner_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS group_members (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id    INTEGER NOT NULL,
            user_id     INTEGER NOT NULL,
            role        TEXT    DEFAULT 'member',
            joined_at   TEXT    DEFAULT (datetime('now')),
            UNIQUE(group_id, user_id),
            FOREIGN KEY(group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id)  REFERENCES users(id)  ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS group_posts (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id    INTEGER NOT NULL,
            post_id     INTEGER NOT NULL,
            FOREIGN KEY(group_id) REFERENCES groups(id) ON DELETE CASCADE,
            FOREIGN KEY(post_id)  REFERENCES posts(id)  ON DELETE CASCADE
        );

        /* ── NOTIFICATIONS ── */
        CREATE TABLE IF NOT EXISTS notifications (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            actor_id    INTEGER,
            type        TEXT    NOT NULL,
            ref_id      INTEGER DEFAULT 0,
            message     TEXT    NOT NULL,
            is_read     INTEGER DEFAULT 0,
            created_at  TEXT    DEFAULT (datetime('now')),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        /* ── STORIES ── */
        CREATE TABLE IF NOT EXISTS stories (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            image       TEXT    NOT NULL,
            caption     TEXT    DEFAULT '',
            expires_at  TEXT    NOT NULL,
            created_at  TEXT    DEFAULT (datetime('now')),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        /* ── TRAFFIC EXCHANGE ── */
        CREATE TABLE IF NOT EXISTS websites (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id       INTEGER NOT NULL,
            url           TEXT    NOT NULL,
            title         TEXT    NOT NULL,
            active        INTEGER DEFAULT 1,
            total_visits  INTEGER DEFAULT 0,
            daily_limit   INTEGER DEFAULT 500,
            created_at    TEXT    DEFAULT (datetime('now')),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS visits (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            visitor_id    INTEGER NOT NULL,
            website_id    INTEGER NOT NULL,
            points_earned INTEGER DEFAULT 1,
            visited_at    TEXT    DEFAULT (datetime('now')),
            FOREIGN KEY(visitor_id)  REFERENCES users(id)  ON DELETE CASCADE,
            FOREIGN KEY(website_id) REFERENCES websites(id) ON DELETE CASCADE
        );

        /* ── WITHDRAWALS ── */
        CREATE TABLE IF NOT EXISTS withdrawals (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id       INTEGER NOT NULL,
            amount        REAL    NOT NULL,
            payeer_account TEXT   NOT NULL,
            status        TEXT    DEFAULT 'pending',
            requested_at  TEXT    DEFAULT (datetime('now')),
            processed_at  TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        /* ── TASKS ── */
        CREATE TABLE IF NOT EXISTS tasks (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            title         TEXT    NOT NULL,
            description   TEXT    NOT NULL,
            points_reward INTEGER NOT NULL,
            task_type     TEXT    NOT NULL,
            active        INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS task_completions (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            task_id     INTEGER NOT NULL,
            done_at     TEXT    DEFAULT (datetime('now')),
            UNIQUE(user_id, task_id)
        );

        /* ── SETTINGS ── */
        CREATE TABLE IF NOT EXISTS settings (
            key   TEXT PRIMARY KEY,
            value TEXT
        );

        /* ── SAVED POSTS ── */
        CREATE TABLE IF NOT EXISTS saved_posts (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id  INTEGER NOT NULL,
            post_id  INTEGER NOT NULL,
            saved_at TEXT DEFAULT (datetime('now')),
            UNIQUE(user_id, post_id)
        );

        /* ── REPORTS ── */
        CREATE TABLE IF NOT EXISTS reports (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            reporter_id INTEGER NOT NULL,
            target_type TEXT    NOT NULL,
            target_id   INTEGER NOT NULL,
            reason      TEXT    NOT NULL,
            created_at  TEXT    DEFAULT (datetime('now'))
        );

        /* ── AFFILIATE SYSTEM ── */
        CREATE TABLE IF NOT EXISTS affiliate_earnings (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            referrer_id     INTEGER NOT NULL,
            referred_id     INTEGER NOT NULL,
            amount          REAL    DEFAULT 0.25,
            status          TEXT    DEFAULT 'pending',
            earned_at       TEXT    DEFAULT (datetime('now')),
            paid_at         TEXT,
            FOREIGN KEY(referrer_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(referred_id) REFERENCES users(id) ON DELETE CASCADE
        );

        /* ── IP TRACKING ── */
        CREATE TABLE IF NOT EXISTS reg_ips (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id         INTEGER NOT NULL,
            ip_address      TEXT    NOT NULL,
            registered_at   TEXT    DEFAULT (datetime('now')),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        /* Add affiliate columns to users if not exist */
        """)

        # Add columns safely (SQLite ALTER TABLE)
        for col_sql in [
            "ALTER TABLE users ADD COLUMN affiliate_balance REAL DEFAULT 0.0",
            "ALTER TABLE users ADD COLUMN affiliate_total   REAL DEFAULT 0.0",
            "ALTER TABLE users ADD COLUMN reg_ip           TEXT DEFAULT ''",
            "ALTER TABLE users ADD COLUMN activity_days    INTEGER DEFAULT 0",
            "ALTER TABLE users ADD COLUMN last_activity    TEXT DEFAULT (datetime('now'))",
        ]:
            try:
                cx.execute(col_sql)
            except Exception:
                pass  # Column already exists

        cx.executescript("""
        SELECT 1; /* continue schema */
        """)

        # Seed settings
        for k, v in [
            ('site_name', 'ZF Social'),
            ('site_tagline', 'Connect · Share · Earn'),
            ('points_per_visit', '1'),
            ('points_per_post', '15'),
            ('points_per_like', '5'),
            ('points_per_comment', '10'),
            ('points_to_rub', '0.001'),
            ('min_withdraw', '50'),
            ('visit_duration', '30'),
            ('affiliate_reward', '0.25'),
            ('affiliate_days', '10'),
        ]:
            cx.execute("INSERT OR IGNORE INTO settings VALUES (?,?)", (k, v))

        # Seed admin
        apw = hashlib.sha256('admin123'.encode()).hexdigest()
        cx.execute("""INSERT OR IGNORE INTO users
            (username,email,password,fullname,is_admin,points,rub_balance,ref_code)
            VALUES (?,?,?,?,1,9999,999.99,?)""",
            ('admin', 'admin@zfsocial.com', apw, 'Administrator', 'ADMIN001'))

        # Seed tasks

        # Seed tasks (removed per user request)
        tasks_seed = []

        # Seed default surf websites (only if none exist)
        wc = cx.execute('SELECT COUNT(*) FROM websites').fetchone()[0]
        if wc == 0:
            default_sites = [
                (1, 'https://chatworld99.weebly.com/', 'ChatWorld99'),
                (1, 'https://guesspap.blogspot.com/', 'GuessPap Blog'),
                (1, 'https://newzpie123.blogspot.com/', 'NewzPie News'),
            ]
            for uid, url, title in default_sites:
                cx.execute('INSERT INTO websites (user_id,url,title) VALUES (?,?,?)',
                           (uid, url, title))

        cx.commit()

# ══════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════
def hp(pw): return hashlib.sha256(pw.encode()).hexdigest()

def get_setting(k):
    with db() as cx:
        r = cx.execute("SELECT value FROM settings WHERE key=?", (k,)).fetchone()
        return r['value'] if r else ''

def get_user(uid=None):
    uid = uid or session.get('user_id')
    if not uid: return None
    with db() as cx:
        return cx.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()

def push_notif(uid, actor_id, ntype, ref_id, msg):
    if uid == actor_id: return
    with db() as cx:
        cx.execute("INSERT INTO notifications (user_id,actor_id,type,ref_id,message) VALUES (?,?,?,?,?)",
                   (uid, actor_id, ntype, ref_id, msg))
        cx.commit()

def unread_notif():
    if 'user_id' not in session: return 0
    with db() as cx:
        r = cx.execute("SELECT COUNT(*) c FROM notifications WHERE user_id=? AND is_read=0",
                       (session['user_id'],)).fetchone()
        return r['c']

def unread_msg():
    if 'user_id' not in session: return 0
    with db() as cx:
        r = cx.execute("SELECT COUNT(*) c FROM messages WHERE receiver_id=? AND is_read=0",
                       (session['user_id'],)).fetchone()
        return r['c']

def friend_status(my_id, other_id):
    with db() as cx:
        r = cx.execute("""SELECT * FROM friends WHERE
            (sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?)""",
            (my_id, other_id, other_id, my_id)).fetchone()
        return r

app.jinja_env.globals.update(
    unread_notif=unread_notif,
    unread_msg=unread_msg,
    get_user=get_user,
    friend_status=friend_status,
    get_setting=get_setting,
)

def login_required(f):
    @wraps(f)
    def wrap(*a, **kw):
        if 'user_id' not in session:
            flash('Please login first.', 'warning')
            return redirect(url_for('login'))
        return f(*a, **kw)
    return wrap

def admin_required(f):
    @wraps(f)
    def wrap(*a, **kw):
        if not session.get('is_admin'):
            abort(403)
        return f(*a, **kw)
    return wrap

# ══════════════════════════════════════════════════════════════
#  AUTH
# ══════════════════════════════════════════════════════════════
@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('feed'))
    with db() as cx:
        stats = {
            'users':  cx.execute("SELECT COUNT(*) c FROM users").fetchone()['c'],
            'posts':  cx.execute("SELECT COUNT(*) c FROM posts").fetchone()['c'],
            'visits': cx.execute("SELECT COUNT(*) c FROM visits").fetchone()['c'],
        }
    return render_template('landing.html', stats=stats)

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        u  = request.form['username'].strip()
        e  = request.form['email'].strip().lower()
        p  = request.form['password']
        fn = request.form.get('fullname','').strip()
        ref = request.form.get('ref','').strip().upper()

        # ── VALIDATION ──────────────────────────────────────────
        if len(p) < 6:
            flash('Password must be at least 6 characters.', 'danger')
            return redirect(url_for('register'))
        if len(u) < 3:
            flash('Username must be at least 3 characters.', 'danger')
            return redirect(url_for('register'))

        # Get visitor IP
        visitor_ip = request.headers.get('X-Forwarded-For', request.remote_addr or '').split(',')[0].strip()

        with db() as cx:
            # ── ANTI-FRAUD: Same IP check (max 2 accounts per IP) ──
            if visitor_ip and visitor_ip not in ('127.0.0.1', '::1', 'localhost'):
                ip_count = cx.execute(
                    "SELECT COUNT(*) FROM reg_ips WHERE ip_address=?", (visitor_ip,)
                ).fetchone()[0]
                if ip_count >= 2:
                    flash('Registration limit reached from your network. Only 2 accounts per IP allowed.', 'danger')
                    return redirect(url_for('register'))

            # ── ANTI-FRAUD: Disposable/fake email domains ──
            blocked_domains = ['mailinator.com','tempmail.com','guerrillamail.com','trashmail.com',
                               '10minutemail.com','yopmail.com','throwam.com','sharklasers.com',
                               'guerrillamailblock.com','grr.la','spam4.me','fakeinbox.com',
                               'mailnull.com','maildrop.cc','dispostable.com']
            email_domain = e.split('@')[-1].lower() if '@' in e else ''
            if email_domain in blocked_domains:
                flash('Disposable/temporary emails are not allowed. Please use a real email address.', 'danger')
                return redirect(url_for('register'))

            rc = secrets.token_hex(4).upper()
            ref_by = None
            if ref:
                rr = cx.execute("SELECT id FROM users WHERE ref_code=?", (ref,)).fetchone()
                if rr:
                    ref_by = rr['id']
                    push_notif(ref_by, 0, 'referral', 0,
                               f'🎉 {u} joined using your referral link!')
            try:
                cur = cx.execute(
                    "INSERT INTO users (username,email,password,fullname,ref_code,referred_by,points,reg_ip) VALUES (?,?,?,?,?,?,?,?)",
                    (u, e, hp(p), fn, rc, ref_by, 150 if ref_by else 100, visitor_ip))
                new_uid = cur.lastrowid
                # Save registration IP
                if visitor_ip:
                    cx.execute("INSERT INTO reg_ips (user_id,ip_address) VALUES (?,?)",
                               (new_uid, visitor_ip))
                cx.commit()
                flash('Account created successfully! Please login.', 'success')
                return redirect(url_for('login'))
            except sqlite3.IntegrityError:
                flash('Username or email already taken.', 'danger')
    return render_template('auth.html', page='register')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        u = request.form['username'].strip()
        p = request.form['password']
        with db() as cx:
            usr = cx.execute("SELECT * FROM users WHERE (username=? OR email=?) AND password=?",
                             (u, u, hp(p))).fetchone()
            if usr:
                if usr['is_banned']:
                    flash('Account banned.', 'danger'); return redirect(url_for('login'))
                session.update({'user_id': usr['id'], 'username': usr['username'],
                                'is_admin': bool(usr['is_admin'])})
                cx.execute("UPDATE users SET last_seen=datetime('now') WHERE id=?", (usr['id'],))
                # Track activity day for affiliate milestone
                today = datetime.datetime.utcnow().strftime('%Y-%m-%d')
                last_act = (usr['last_seen'] or '')[:10]
                if last_act != today:
                    cx.execute("""UPDATE users SET
                        activity_days = activity_days + 1
                        WHERE id=?""", (usr['id'],))
                    # Check affiliate milestone: referred user completed 10 days
                    act_days_row = cx.execute(
                        "SELECT activity_days, referred_by FROM users WHERE id=?", (usr['id'],)
                    ).fetchone()
                    if act_days_row and act_days_row['referred_by']:
                        req_days = int(get_setting('affiliate_days') or 10)
                        if act_days_row['activity_days'] + 1 >= req_days:
                            # Check not already paid
                            already = cx.execute(
                                "SELECT id FROM affiliate_earnings WHERE referred_id=? AND status='paid'",
                                (usr['id'],)
                            ).fetchone()
                            if not already:
                                reward = float(get_setting('affiliate_reward') or 0.25)
                                ref_uid = act_days_row['referred_by']
                                cx.execute(
                                    "INSERT OR IGNORE INTO affiliate_earnings (referrer_id,referred_id,amount,status,paid_at) VALUES (?,?,?,'paid',datetime('now'))",
                                    (ref_uid, usr['id'], reward)
                                )
                                cx.execute(
                                    "UPDATE users SET affiliate_balance=affiliate_balance+?, affiliate_total=affiliate_total+? WHERE id=?",
                                    (reward, reward, ref_uid)
                                )
                                push_notif(ref_uid, usr['id'], 'affiliate', usr['id'],
                                    f"💰 Affiliate reward! {usr['username']} completed 10 days — you earned ₽{reward}!")
                cx.commit()
                return redirect(url_for('feed'))
            flash('Invalid credentials.', 'danger')
    return render_template('auth.html', page='login')

@app.route('/logout')
def logout():
    session.clear(); return redirect(url_for('index'))

# ══════════════════════════════════════════════════════════════
#  FEED
# ══════════════════════════════════════════════════════════════
@app.route('/feed')
@login_required
def feed():
    uid = session['user_id']
    with db() as cx:
        # Friends + following IDs
        friend_ids = [r['sender_id'] if r['receiver_id']==uid else r['receiver_id']
                      for r in cx.execute("""SELECT * FROM friends
                          WHERE (sender_id=? OR receiver_id=?) AND status='accepted'""",
                          (uid, uid)).fetchall()]
        follow_ids = [r['following_id'] for r in
                      cx.execute("SELECT following_id FROM follows WHERE follower_id=?", (uid,)).fetchall()]
        visible_ids = list(set(friend_ids + follow_ids + [uid]))
        placeholders = ','.join('?' * len(visible_ids))

        posts = cx.execute(f"""
            SELECT p.*, u.username, u.fullname, u.avatar, u.is_verified,
                   (SELECT COUNT(*) FROM likes WHERE post_id=p.id) AS like_count,
                   (SELECT COUNT(*) FROM comments WHERE post_id=p.id) AS comment_count,
                   (SELECT react_type FROM likes WHERE post_id=p.id AND user_id=?) AS my_react,
                   (SELECT COUNT(*) FROM saved_posts WHERE post_id=p.id AND user_id=?) AS is_saved
            FROM posts p JOIN users u ON p.user_id=u.id
            WHERE p.user_id IN ({placeholders}) AND p.privacy != 'private'
            ORDER BY p.created_at DESC LIMIT 40
        """, [uid, uid] + visible_ids).fetchall()

        stories = cx.execute("""
            SELECT s.*, u.username, u.avatar FROM stories s
            JOIN users u ON s.user_id=u.id
            WHERE s.expires_at > datetime('now')
            AND s.user_id IN ({})
            ORDER BY s.created_at DESC
        """.format(placeholders), visible_ids).fetchall()

        suggestions = cx.execute("""
            SELECT u.id, u.username, u.fullname, u.avatar, u.is_verified,
                   (SELECT COUNT(*) FROM follows WHERE following_id=u.id) AS followers
            FROM users u
            WHERE u.id != ? AND u.is_banned=0
            AND u.id NOT IN (
                SELECT CASE WHEN sender_id=? THEN receiver_id ELSE sender_id END
                FROM friends WHERE sender_id=? OR receiver_id=?
            )
            ORDER BY RANDOM() LIMIT 5
        """, (uid, uid, uid, uid)).fetchall()

        u = get_user(uid)
        ppt = float(get_setting('points_to_rub') or 0.001)
        today_pts = cx.execute("""SELECT SUM(points_earned) s FROM visits
            WHERE visitor_id=? AND date(visited_at)=date('now')""", (uid,)).fetchone()['s'] or 0

    return render_template('feed.html', u=u, posts=posts, stories=stories,
                           suggestions=suggestions, ppt=ppt, today_pts=today_pts)

@app.route('/post/create', methods=['POST'])
@login_required
def create_post():
    uid = session['user_id']
    content = request.form.get('content','').strip()
    feeling = request.form.get('feeling','')
    loc     = request.form.get('location','')
    privacy = request.form.get('privacy','public')
    if not content and not request.files.get('image'):
        flash('Post cannot be empty.', 'warning')
        return redirect(url_for('feed'))
    img = ''
    f = request.files.get('image')
    if f and f.filename:
        ext = f.filename.rsplit('.',1)[-1].lower()
        fname = f"{secrets.token_hex(8)}.{ext}"
        f.save(os.path.join(UPLOAD_FOLDER, fname))
        img = fname
    pts_post = int(get_setting('points_per_post') or 15)
    with db() as cx:
        cx.execute("INSERT INTO posts (user_id,content,image,feeling,location,privacy) VALUES (?,?,?,?,?,?)",
                   (uid, content, img, feeling, loc, privacy))
        # +15 points for posting
        cx.execute("UPDATE users SET points=points+? WHERE id=?", (pts_post, uid))
        cx.commit()
    return redirect(request.referrer or url_for('feed'))

@app.route('/post/<int:pid>')
@login_required
def view_post(pid):
    uid = session['user_id']
    with db() as cx:
        post = cx.execute("""
            SELECT p.*, u.username, u.fullname, u.avatar, u.is_verified,
                   (SELECT COUNT(*) FROM likes WHERE post_id=p.id) AS like_count,
                   (SELECT react_type FROM likes WHERE post_id=p.id AND user_id=?) AS my_react,
                   (SELECT COUNT(*) FROM saved_posts WHERE post_id=p.id AND user_id=?) AS is_saved
            FROM posts p JOIN users u ON p.user_id=u.id WHERE p.id=?
        """, (uid, uid, pid)).fetchone()
        if not post: abort(404)
        comments = cx.execute("""
            SELECT c.*, u.username, u.fullname, u.avatar FROM comments c
            JOIN users u ON c.user_id=u.id WHERE c.post_id=? AND c.parent_id IS NULL
            ORDER BY c.created_at ASC
        """, (pid,)).fetchall()
    return render_template('post_detail.html', u=get_user(), post=post, comments=comments)

@app.route('/post/delete/<int:pid>')
@login_required
def delete_post(pid):
    uid = session['user_id']
    with db() as cx:
        p = cx.execute("SELECT * FROM posts WHERE id=?", (pid,)).fetchone()
        if p and (p['user_id'] == uid or session.get('is_admin')):
            cx.execute("DELETE FROM posts WHERE id=?", (pid,))
            cx.commit()
    return redirect(request.referrer or url_for('feed'))

# ── LIKE ──
@app.route('/like/<int:pid>', methods=['POST'])
@login_required
def like_post(pid):
    uid = session['user_id']
    react = request.json.get('type', 'like')
    with db() as cx:
        ex = cx.execute("SELECT * FROM likes WHERE user_id=? AND post_id=?", (uid, pid)).fetchone()
        if ex:
            if ex['react_type'] == react:
                cx.execute("DELETE FROM likes WHERE user_id=? AND post_id=?", (uid, pid))
                action = 'unliked'
            else:
                cx.execute("UPDATE likes SET react_type=? WHERE user_id=? AND post_id=?", (react, uid, pid))
                action = 'reacted'
        else:
            cx.execute("INSERT INTO likes (user_id,post_id,react_type) VALUES (?,?,?)", (uid, pid, react))
            action = 'liked'
            post_owner = cx.execute("SELECT user_id FROM posts WHERE id=?", (pid,)).fetchone()
            if post_owner:
                u = get_user(uid)
                push_notif(post_owner['user_id'], uid, 'like', pid,
                           f'{u["username"]} reacted to your post')
            # +5 points for the liker
            pts_like = int(get_setting('points_per_like') or 5)
            cx.execute("UPDATE users SET points=points+? WHERE id=?", (pts_like, uid))
        count = cx.execute("SELECT COUNT(*) c FROM likes WHERE post_id=?", (pid,)).fetchone()['c']
        cx.commit()
    return jsonify({'ok': True, 'action': action, 'count': count,
                    'pts': int(get_setting('points_per_like') or 5) if action=='liked' else 0})

# ── COMMENT ──
@app.route('/comment/<int:pid>', methods=['POST'])
@login_required
def comment_post(pid):
    uid = session['user_id']
    content = request.form.get('content','').strip()
    parent  = request.form.get('parent_id') or None
    if not content: return redirect(request.referrer or url_for('feed'))
    pts_comment = int(get_setting('points_per_comment') or 10)
    with db() as cx:
        cx.execute("INSERT INTO comments (user_id,post_id,parent_id,content) VALUES (?,?,?,?)",
                   (uid, pid, parent, content))
        owner = cx.execute("SELECT user_id FROM posts WHERE id=?", (pid,)).fetchone()
        if owner:
            u = get_user(uid)
            push_notif(owner['user_id'], uid, 'comment', pid,
                       f'{u["username"]} commented on your post')
        # +10 points for commenter
        cx.execute("UPDATE users SET points=points+? WHERE id=?", (pts_comment, uid))
        cx.commit()
    return redirect(request.referrer or url_for('view_post', pid=pid))

# ── SAVE POST ──
@app.route('/save/<int:pid>', methods=['POST'])
@login_required
def save_post(pid):
    uid = session['user_id']
    with db() as cx:
        ex = cx.execute("SELECT id FROM saved_posts WHERE user_id=? AND post_id=?", (uid,pid)).fetchone()
        if ex:
            cx.execute("DELETE FROM saved_posts WHERE user_id=? AND post_id=?", (uid,pid))
            saved = False
        else:
            cx.execute("INSERT INTO saved_posts (user_id,post_id) VALUES (?,?)", (uid,pid))
            saved = True
        cx.commit()
    return jsonify({'ok': True, 'saved': saved})

# ── REPORT ──
@app.route('/report', methods=['POST'])
@login_required
def report():
    with db() as cx:
        cx.execute("INSERT INTO reports (reporter_id,target_type,target_id,reason) VALUES (?,?,?,?)",
                   (session['user_id'], request.form['type'], request.form['id'], request.form['reason']))
        cx.commit()
    return jsonify({'ok': True})

# ══════════════════════════════════════════════════════════════
#  STORIES
# ══════════════════════════════════════════════════════════════
@app.route('/story/add', methods=['POST'])
@login_required
def add_story():
    f = request.files.get('image')
    caption = request.form.get('caption','')
    if f and f.filename:
        ext = f.filename.rsplit('.',1)[-1].lower()
        fname = f"{secrets.token_hex(8)}.{ext}"
        f.save(os.path.join(UPLOAD_FOLDER, fname))
        expires = (datetime.datetime.utcnow() + datetime.timedelta(hours=24)).strftime('%Y-%m-%d %H:%M:%S')
        with db() as cx:
            cx.execute("INSERT INTO stories (user_id,image,caption,expires_at) VALUES (?,?,?,?)",
                       (session['user_id'], fname, caption, expires))
            cx.commit()
    return redirect(url_for('feed'))

# ══════════════════════════════════════════════════════════════
#  PROFILE
# ══════════════════════════════════════════════════════════════
@app.route('/profile/<username>')
@login_required
def profile(username):
    uid = session['user_id']
    with db() as cx:
        target = cx.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if not target: abort(404)
        tid = target['id']
        posts = cx.execute("""
            SELECT p.*,
                   (SELECT COUNT(*) FROM likes WHERE post_id=p.id) AS like_count,
                   (SELECT COUNT(*) FROM comments WHERE post_id=p.id) AS comment_count,
                   (SELECT react_type FROM likes WHERE post_id=p.id AND user_id=?) AS my_react
            FROM posts p WHERE p.user_id=?
            ORDER BY p.created_at DESC
        """, (uid, tid)).fetchall()
        friends_count  = cx.execute("""SELECT COUNT(*) c FROM friends
            WHERE (sender_id=? OR receiver_id=?) AND status='accepted'""", (tid,tid)).fetchone()['c']
        followers_count = cx.execute("SELECT COUNT(*) c FROM follows WHERE following_id=?", (tid,)).fetchone()['c']
        following_count = cx.execute("SELECT COUNT(*) c FROM follows WHERE follower_id=?", (tid,)).fetchone()['c']
        is_following = bool(cx.execute("SELECT id FROM follows WHERE follower_id=? AND following_id=?",
                                       (uid, tid)).fetchone())
        fs = friend_status(uid, tid)
        photos = cx.execute("SELECT * FROM posts WHERE user_id=? AND image!='' ORDER BY created_at DESC LIMIT 9", (tid,)).fetchall()
        mutual_friends = []
    return render_template('profile.html', u=get_user(), target=target, posts=posts,
                           friends_count=friends_count, followers_count=followers_count,
                           following_count=following_count, is_following=is_following,
                           fs=fs, photos=photos, mutual_friends=mutual_friends)

@app.route('/profile/edit', methods=['GET','POST'])
@login_required
def edit_profile():
    uid = session['user_id']
    u = get_user(uid)
    if request.method == 'POST':
        fields = {
            'fullname': request.form.get('fullname','').strip(),
            'bio':      request.form.get('bio','').strip(),
            'location': request.form.get('location','').strip(),
            'website':  request.form.get('website','').strip(),
            'gender':   request.form.get('gender','').strip(),
            'dob':      request.form.get('dob','').strip(),
        }
        av = request.files.get('avatar')
        cv = request.files.get('cover')
        if av and av.filename:
            ext = av.filename.rsplit('.',1)[-1].lower()
            fname = f"av_{uid}.{ext}"
            av.save(os.path.join(UPLOAD_FOLDER, fname))
            fields['avatar'] = fname
        if cv and cv.filename:
            ext = cv.filename.rsplit('.',1)[-1].lower()
            fname = f"cv_{uid}.{ext}"
            cv.save(os.path.join(UPLOAD_FOLDER, fname))
            fields['cover'] = fname
        sets = ', '.join(f"{k}=?" for k in fields)
        with db() as cx:
            cx.execute(f"UPDATE users SET {sets} WHERE id=?", list(fields.values()) + [uid])
            cx.commit()
        flash('Profile updated!', 'success')
        return redirect(url_for('profile', username=session['username']))
    return render_template('edit_profile.html', u=u)

# ══════════════════════════════════════════════════════════════
#  FRIENDS & FOLLOW
# ══════════════════════════════════════════════════════════════
@app.route('/friend/<action>/<int:other_id>')
@login_required
def friend_action(action, other_id):
    uid = session['user_id']
    with db() as cx:
        if action == 'add':
            cx.execute("INSERT OR IGNORE INTO friends (sender_id,receiver_id) VALUES (?,?)", (uid, other_id))
            o = get_user(other_id)
            push_notif(other_id, uid, 'friend_req', uid,
                       f'{session["username"]} sent you a friend request')
        elif action == 'accept':
            cx.execute("UPDATE friends SET status='accepted' WHERE sender_id=? AND receiver_id=?", (other_id, uid))
            push_notif(other_id, uid, 'friend_accept', uid,
                       f'{session["username"]} accepted your friend request')
        elif action == 'decline':
            cx.execute("DELETE FROM friends WHERE sender_id=? AND receiver_id=?", (other_id, uid))
        elif action == 'unfriend':
            cx.execute("DELETE FROM friends WHERE (sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?)",
                       (uid, other_id, other_id, uid))
        elif action == 'cancel':
            cx.execute("DELETE FROM friends WHERE sender_id=? AND receiver_id=?", (uid, other_id))
        cx.commit()
    return redirect(request.referrer or url_for('profile', username=get_user(other_id)['username']))

@app.route('/follow/<int:other_id>', methods=['POST'])
@login_required
def toggle_follow(other_id):
    uid = session['user_id']
    with db() as cx:
        ex = cx.execute("SELECT id FROM follows WHERE follower_id=? AND following_id=?", (uid, other_id)).fetchone()
        if ex:
            cx.execute("DELETE FROM follows WHERE follower_id=? AND following_id=?", (uid, other_id))
            following = False
        else:
            cx.execute("INSERT INTO follows (follower_id,following_id) VALUES (?,?)", (uid, other_id))
            following = True
            push_notif(other_id, uid, 'follow', uid, f'{session["username"]} started following you')
        count = cx.execute("SELECT COUNT(*) c FROM follows WHERE following_id=?", (other_id,)).fetchone()['c']
        cx.commit()
    return jsonify({'ok': True, 'following': following, 'count': count})

@app.route('/friends')
@login_required
def friends_page():
    uid = session['user_id']
    with db() as cx:
        friends = cx.execute("""
            SELECT u.*, f.status, f.sender_id FROM friends f
            JOIN users u ON u.id = CASE WHEN f.sender_id=? THEN f.receiver_id ELSE f.sender_id END
            WHERE (f.sender_id=? OR f.receiver_id=?) AND f.status='accepted'
        """, (uid,uid,uid)).fetchall()
        requests = cx.execute("""
            SELECT u.* FROM friends f JOIN users u ON u.id=f.sender_id
            WHERE f.receiver_id=? AND f.status='pending'
        """, (uid,)).fetchall()
        sent = cx.execute("""
            SELECT u.id FROM friends f JOIN users u ON u.id=f.receiver_id
            WHERE f.sender_id=? AND f.status='pending'
        """, (uid,)).fetchall()
        sent_ids = [r['id'] for r in sent]
    return render_template('friends.html', u=get_user(), friends=friends,
                           requests=requests, sent_ids=sent_ids)

# ══════════════════════════════════════════════════════════════
#  MESSAGES
# ══════════════════════════════════════════════════════════════
@app.route('/messages')
@login_required
def messages():
    uid = session['user_id']
    with db() as cx:
        convos = cx.execute("""
            SELECT DISTINCT
                CASE WHEN m.sender_id=? THEN m.receiver_id ELSE m.sender_id END AS other_id,
                u.username, u.fullname, u.avatar, u.is_verified,
                (SELECT content FROM messages m2 WHERE
                    (m2.sender_id=? AND m2.receiver_id=CASE WHEN m.sender_id=? THEN m.receiver_id ELSE m.sender_id END)
                    OR (m2.sender_id=CASE WHEN m.sender_id=? THEN m.receiver_id ELSE m.sender_id END AND m2.receiver_id=?)
                    ORDER BY m2.created_at DESC LIMIT 1) AS last_msg,
                (SELECT m2.created_at FROM messages m2 WHERE
                    (m2.sender_id=? AND m2.receiver_id=CASE WHEN m.sender_id=? THEN m.receiver_id ELSE m.sender_id END)
                    OR (m2.sender_id=CASE WHEN m.sender_id=? THEN m.receiver_id ELSE m.sender_id END AND m2.receiver_id=?)
                    ORDER BY m2.created_at DESC LIMIT 1) AS last_time,
                (SELECT COUNT(*) FROM messages m2 WHERE
                    m2.sender_id=CASE WHEN m.sender_id=? THEN m.receiver_id ELSE m.sender_id END
                    AND m2.receiver_id=? AND m2.is_read=0) AS unread
            FROM messages m
            JOIN users u ON u.id = CASE WHEN m.sender_id=? THEN m.receiver_id ELSE m.sender_id END
            WHERE m.sender_id=? OR m.receiver_id=?
            GROUP BY other_id ORDER BY last_time DESC
        """, (uid, uid,uid,uid,uid, uid,uid,uid,uid, uid,uid, uid, uid,uid)).fetchall()
    return render_template('messages.html', u=get_user(), convos=convos, active_id=None)

@app.route('/messages/<int:other_id>', methods=['GET','POST'])
@login_required
def chat(other_id):
    uid = session['user_id']
    other = get_user(other_id)
    if not other: abort(404)
    if request.method == 'POST':
        content = request.form.get('content','').strip()
        if content:
            with db() as cx:
                cx.execute("INSERT INTO messages (sender_id,receiver_id,content) VALUES (?,?,?)",
                           (uid, other_id, content))
                cx.commit()
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'ok': True})
        return redirect(url_for('chat', other_id=other_id))

    with db() as cx:
        msgs = cx.execute("""
            SELECT m.*, u.username, u.avatar FROM messages m
            JOIN users u ON u.id=m.sender_id
            WHERE (sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?)
            ORDER BY m.created_at ASC
        """, (uid, other_id, other_id, uid)).fetchall()
        cx.execute("UPDATE messages SET is_read=1 WHERE sender_id=? AND receiver_id=?", (other_id, uid))

        convos = cx.execute("""
            SELECT DISTINCT
                CASE WHEN m.sender_id=? THEN m.receiver_id ELSE m.sender_id END AS other_id,
                u.username, u.fullname, u.avatar, u.is_verified,
                (SELECT m2.content FROM messages m2 WHERE
                    (m2.sender_id=? AND m2.receiver_id=CASE WHEN m.sender_id=? THEN m.receiver_id ELSE m.sender_id END)
                    OR (m2.sender_id=CASE WHEN m.sender_id=? THEN m.receiver_id ELSE m.sender_id END AND m2.receiver_id=?)
                    ORDER BY m2.created_at DESC LIMIT 1) AS last_msg,
                (SELECT COUNT(*) FROM messages m2 WHERE
                    m2.sender_id=CASE WHEN m.sender_id=? THEN m.receiver_id ELSE m.sender_id END
                    AND m2.receiver_id=? AND m2.is_read=0) AS unread
            FROM messages m
            JOIN users u ON u.id = CASE WHEN m.sender_id=? THEN m.receiver_id ELSE m.sender_id END
            WHERE m.sender_id=? OR m.receiver_id=?
            GROUP BY other_id ORDER BY last_msg DESC
        """, (uid, uid,uid,uid,uid, uid,uid, uid, uid,uid)).fetchall()
        cx.commit()
    return render_template('messages.html', u=get_user(), convos=convos,
                           msgs=msgs, other=other, active_id=other_id)

@app.route('/messages/poll/<int:other_id>')
@login_required
def poll_messages(other_id):
    uid = session['user_id']
    after = request.args.get('after', '2000-01-01')
    with db() as cx:
        msgs = cx.execute("""
            SELECT m.*, u.username, u.avatar FROM messages m
            JOIN users u ON u.id=m.sender_id
            WHERE ((sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?))
            AND m.created_at > ?
            ORDER BY m.created_at ASC
        """, (uid, other_id, other_id, uid, after)).fetchall()
        cx.execute("UPDATE messages SET is_read=1 WHERE sender_id=? AND receiver_id=?", (other_id, uid))
        cx.commit()
    return jsonify([dict(m) for m in msgs])

# ══════════════════════════════════════════════════════════════
#  GROUPS
# ══════════════════════════════════════════════════════════════
@app.route('/groups')
@login_required
def groups():
    uid = session['user_id']
    with db() as cx:
        my_groups = cx.execute("""
            SELECT g.*, u.username as owner_name,
                   (SELECT COUNT(*) FROM group_members WHERE group_id=g.id) AS member_count
            FROM groups g JOIN users u ON u.id=g.owner_id
            JOIN group_members gm ON gm.group_id=g.id AND gm.user_id=?
            ORDER BY g.created_at DESC
        """, (uid,)).fetchall()
        discover = cx.execute("""
            SELECT g.*, u.username as owner_name,
                   (SELECT COUNT(*) FROM group_members WHERE group_id=g.id) AS member_count
            FROM groups g JOIN users u ON u.id=g.owner_id
            WHERE g.id NOT IN (SELECT group_id FROM group_members WHERE user_id=?)
            ORDER BY member_count DESC LIMIT 10
        """, (uid,)).fetchall()
    return render_template('groups.html', u=get_user(), my_groups=my_groups, discover=discover)

@app.route('/groups/create', methods=['GET','POST'])
@login_required
def create_group():
    if request.method == 'POST':
        name = request.form['name'].strip()
        desc = request.form.get('description','').strip()
        priv = request.form.get('privacy','public')
        uid  = session['user_id']
        with db() as cx:
            cur = cx.execute("INSERT INTO groups (name,description,privacy,owner_id) VALUES (?,?,?,?)",
                             (name, desc, priv, uid))
            gid = cur.lastrowid
            cx.execute("INSERT INTO group_members (group_id,user_id,role) VALUES (?,?,?)", (gid, uid, 'admin'))
            cx.commit()
        return redirect(url_for('view_group', gid=gid))
    return render_template('group_create.html', u=get_user())

@app.route('/groups/<int:gid>')
@login_required
def view_group(gid):
    uid = session['user_id']
    with db() as cx:
        group = cx.execute("""
            SELECT g.*, u.username as owner_name,
                   (SELECT COUNT(*) FROM group_members WHERE group_id=g.id) AS member_count
            FROM groups g JOIN users u ON u.id=g.owner_id WHERE g.id=?
        """, (gid,)).fetchone()
        if not group: abort(404)
        is_member = bool(cx.execute("SELECT id FROM group_members WHERE group_id=? AND user_id=?",
                                    (gid, uid)).fetchone())
        members = cx.execute("""
            SELECT u.id, u.username, u.fullname, u.avatar, u.is_verified, gm.role
            FROM group_members gm JOIN users u ON u.id=gm.user_id WHERE gm.group_id=? LIMIT 20
        """, (gid,)).fetchall()
        posts = cx.execute("""
            SELECT p.*, u.username, u.fullname, u.avatar, u.is_verified,
                   (SELECT COUNT(*) FROM likes WHERE post_id=p.id) AS like_count,
                   (SELECT COUNT(*) FROM comments WHERE post_id=p.id) AS comment_count,
                   (SELECT react_type FROM likes WHERE post_id=p.id AND user_id=?) AS my_react
            FROM group_posts gp JOIN posts p ON p.id=gp.post_id
            JOIN users u ON u.id=p.user_id WHERE gp.group_id=?
            ORDER BY p.created_at DESC
        """, (uid, gid)).fetchall()
    return render_template('group_view.html', u=get_user(), group=group,
                           is_member=is_member, members=members, posts=posts)

@app.route('/groups/<int:gid>/join')
@login_required
def join_group(gid):
    uid = session['user_id']
    with db() as cx:
        cx.execute("INSERT OR IGNORE INTO group_members (group_id,user_id) VALUES (?,?)", (gid, uid))
        cx.commit()
    return redirect(url_for('view_group', gid=gid))

@app.route('/groups/<int:gid>/leave')
@login_required
def leave_group(gid):
    uid = session['user_id']
    with db() as cx:
        cx.execute("DELETE FROM group_members WHERE group_id=? AND user_id=?", (gid, uid))
        cx.commit()
    return redirect(url_for('groups'))

@app.route('/groups/<int:gid>/post', methods=['POST'])
@login_required
def group_post(gid):
    uid = session['user_id']
    content = request.form.get('content','').strip()
    if not content: return redirect(url_for('view_group', gid=gid))
    img = ''
    f = request.files.get('image')
    if f and f.filename:
        ext = f.filename.rsplit('.',1)[-1].lower()
        fname = f"{secrets.token_hex(8)}.{ext}"
        f.save(os.path.join(UPLOAD_FOLDER, fname))
        img = fname
    with db() as cx:
        cur = cx.execute("INSERT INTO posts (user_id,content,image) VALUES (?,?,?)", (uid, content, img))
        cx.execute("INSERT INTO group_posts (group_id,post_id) VALUES (?,?)", (gid, cur.lastrowid))
        cx.commit()
    return redirect(url_for('view_group', gid=gid))

# ══════════════════════════════════════════════════════════════
#  SEARCH
# ══════════════════════════════════════════════════════════════
@app.route('/search')
@login_required
def search():
    q = request.args.get('q','').strip()
    uid = session['user_id']
    users, posts, groups = [], [], []
    if q:
        like = f'%{q}%'
        with db() as cx:
            users  = cx.execute("SELECT * FROM users WHERE username LIKE ? OR fullname LIKE ? LIMIT 10",
                                 (like, like)).fetchall()
            posts  = cx.execute("""SELECT p.*, u.username, u.avatar FROM posts p
                JOIN users u ON p.user_id=u.id WHERE p.content LIKE ? LIMIT 20""", (like,)).fetchall()
            groups = cx.execute("SELECT * FROM groups WHERE name LIKE ? OR description LIKE ? LIMIT 10",
                                 (like, like)).fetchall()
    return render_template('search.html', u=get_user(), q=q, users=users, posts=posts, groups=groups)

# ══════════════════════════════════════════════════════════════
#  NOTIFICATIONS
# ══════════════════════════════════════════════════════════════
@app.route('/notifications')
@login_required
def notifications():
    uid = session['user_id']
    with db() as cx:
        notifs = cx.execute("""
            SELECT n.*, u.username, u.avatar FROM notifications n
            LEFT JOIN users u ON u.id=n.actor_id
            WHERE n.user_id=? ORDER BY n.created_at DESC LIMIT 50
        """, (uid,)).fetchall()
        cx.execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (uid,))
        cx.commit()
    return render_template('notifications.html', u=get_user(), notifs=notifs)

@app.route('/notifications/count')
@login_required
def notif_count():
    return jsonify({'count': unread_notif(), 'msgs': unread_msg()})

# ══════════════════════════════════════════════════════════════
#  TRAFFIC EXCHANGE
# ══════════════════════════════════════════════════════════════
@app.route('/traffic')
@login_required
def traffic():
    uid = session['user_id']
    with db() as cx:
        my_sites = cx.execute("SELECT * FROM websites WHERE user_id=? ORDER BY id DESC", (uid,)).fetchall()
        u = get_user(uid)
        today_pts = cx.execute("""SELECT SUM(points_earned) s FROM visits
            WHERE visitor_id=? AND date(visited_at)=date('now')""", (uid,)).fetchone()['s'] or 0
        ppt = float(get_setting('points_to_rub') or 0.001)
        total_visits = cx.execute("SELECT COUNT(*) c FROM visits WHERE visitor_id=?", (uid,)).fetchone()['c']
    return render_template('traffic.html', u=u, my_sites=my_sites,
                           today_pts=today_pts, ppt=ppt, total_visits=total_visits)

@app.route('/traffic/surf')
@login_required
def surf():
    uid = session['user_id']
    duration = int(get_setting('visit_duration') or 30)
    with db() as cx:
        site = cx.execute("""
            SELECT w.*, u.username as owner FROM websites w
            JOIN users u ON w.user_id=u.id
            WHERE w.active=1 AND w.user_id!=?
            AND w.id NOT IN (
                SELECT website_id FROM visits WHERE visitor_id=? AND date(visited_at)=date('now')
            )
            ORDER BY RANDOM() LIMIT 1
        """, (uid, uid)).fetchone()
        u = get_user(uid)
    return render_template('surf.html', u=u, site=site, duration=duration)

@app.route('/traffic/surf/complete', methods=['POST'])
@login_required
def surf_complete():
    uid = session['user_id']
    sid = request.json.get('site_id')
    pts = int(get_setting('points_per_visit') or 1)
    with db() as cx:
        already = cx.execute("""SELECT id FROM visits WHERE visitor_id=? AND website_id=?
            AND date(visited_at)=date('now')""", (uid, sid)).fetchone()
        if already: return jsonify({'ok': False, 'msg': 'Already visited today'})
        cx.execute("INSERT INTO visits (visitor_id,website_id,points_earned) VALUES (?,?,?)", (uid, sid, pts))
        cx.execute("UPDATE users SET points=points+?, total_visits=total_visits+1 WHERE id=?", (pts, uid))
        cx.execute("UPDATE websites SET total_visits=total_visits+1 WHERE id=?", (sid,))
        cx.commit()
    return jsonify({'ok': True, 'points': pts})

@app.route('/traffic/surf/next')
@login_required
def surf_next():
    uid = session['user_id']
    with db() as cx:
        site = cx.execute("""
            SELECT w.*, u.username as owner FROM websites w
            JOIN users u ON w.user_id=u.id
            WHERE w.active=1 AND w.user_id!=?
            AND w.id NOT IN (
                SELECT website_id FROM visits WHERE visitor_id=? AND date(visited_at)=date('now')
            )
            ORDER BY RANDOM() LIMIT 1
        """, (uid, uid)).fetchone()
    if site: return jsonify({'ok': True, 'id': site['id'], 'url': site['url'], 'title': site['title'], 'owner': site['owner']})
    return jsonify({'ok': False})

@app.route('/traffic/site/add', methods=['GET','POST'])
@login_required
def add_site():
    if request.method == 'POST':
        url   = request.form['url'].strip()
        title = request.form['title'].strip()
        if not url.startswith('http'): url = 'https://' + url
        with db() as cx:
            cx.execute("INSERT INTO websites (user_id,url,title) VALUES (?,?,?)",
                       (session['user_id'], url, title))
            cx.commit()
        flash('Website added!', 'success')
        return redirect(url_for('traffic'))
    return render_template('add_site.html', u=get_user())

@app.route('/traffic/site/delete/<int:wid>')
@login_required
def delete_site(wid):
    with db() as cx:
        cx.execute("DELETE FROM websites WHERE id=? AND user_id=?", (wid, session['user_id']))
        cx.commit()
    return redirect(url_for('traffic'))

# ── POINTS & WITHDRAW ──
@app.route('/wallet')
@login_required
def wallet():
    uid = session['user_id']
    with db() as cx:
        u = get_user(uid)
        ppt = float(get_setting('points_to_rub') or 0.001)
        min_w = float(get_setting('min_withdraw') or 50)
        history = cx.execute("""SELECT v.*, w.title FROM visits v
            JOIN websites w ON v.website_id=w.id
            WHERE v.visitor_id=? ORDER BY v.visited_at DESC LIMIT 30""", (uid,)).fetchall()
        withdrawals = cx.execute("SELECT * FROM withdrawals WHERE user_id=? ORDER BY requested_at DESC",
                                  (uid,)).fetchall()
    return render_template('wallet.html', u=u, ppt=ppt, min_w=min_w,
                           history=history, withdrawals=withdrawals)

@app.route('/wallet/convert', methods=['POST'])
@login_required
def convert_points():
    uid = session['user_id']
    pts = int(request.form.get('points', 0))
    ppt = float(get_setting('points_to_rub') or 0.001)
    with db() as cx:
        u = cx.execute("SELECT points FROM users WHERE id=?", (uid,)).fetchone()
        if pts < 1 or pts > u['points']:
            flash('Invalid amount.', 'danger'); return redirect(url_for('wallet'))
        rub = round(pts * ppt, 2)
        cx.execute("UPDATE users SET points=points-?, rub_balance=rub_balance+? WHERE id=?", (pts, rub, uid))
        cx.commit()
    flash(f'Converted {pts} pts → ₽{rub}', 'success')
    return redirect(url_for('wallet'))

@app.route('/wallet/withdraw', methods=['POST'])
@login_required
def withdraw():
    uid = session['user_id']
    amt = float(request.form.get('amount', 0))
    payeer = request.form.get('payeer','').strip()
    min_w = float(get_setting('min_withdraw') or 50)
    with db() as cx:
        u = cx.execute("SELECT rub_balance FROM users WHERE id=?", (uid,)).fetchone()
        if amt < min_w or amt > u['rub_balance'] or not payeer:
            flash('Invalid withdrawal.', 'danger'); return redirect(url_for('wallet'))
        cx.execute("UPDATE users SET rub_balance=rub_balance-? WHERE id=?", (amt, uid))
        cx.execute("INSERT INTO withdrawals (user_id,amount,payeer_account) VALUES (?,?,?)", (uid, amt, payeer))
        cx.commit()
    flash(f'Withdrawal of ₽{amt} to Payeer {payeer} requested!', 'success')
    return redirect(url_for('wallet'))

# ══════════════════════════════════════════════════════════════
# ══════════════════════════════════════════════════════════════
#  MEMBERS (JOINED USERS PAGE)
# ══════════════════════════════════════════════════════════════
@app.route('/members')
@login_required
def members():
    uid = session['user_id']
    sort = request.args.get('sort','joined')
    order_map = {
        'joined':  'u.joined_at DESC',
        'points':  'u.points DESC',
        'visits':  'u.total_visits DESC',
        'active':  'u.last_seen DESC',
    }
    order = order_map.get(sort, 'u.joined_at DESC')
    with db() as cx:
        all_users = cx.execute(f"""
            SELECT u.*,
                (SELECT COUNT(*) FROM posts WHERE user_id=u.id) AS post_count,
                (SELECT COUNT(*) FROM websites WHERE user_id=u.id AND active=1) AS site_count,
                (SELECT COUNT(*) FROM friends WHERE (sender_id=u.id OR receiver_id=u.id) AND status='accepted') AS friend_count
            FROM users u WHERE u.is_banned=0 ORDER BY {order}
        """).fetchall()
        total = len(all_users)
        new_today = cx.execute("SELECT COUNT(*) c FROM users WHERE date(joined_at)=date('now')").fetchone()['c']
    return render_template('members.html', u=get_user(), members=all_users,
                           total=total, new_today=new_today, sort=sort)

# ══════════════════════════════════════════════════════════════
#  SAVED POSTS
# ══════════════════════════════════════════════════════════════
@app.route('/saved')
@login_required
def saved_posts():
    uid = session['user_id']
    with db() as cx:
        posts = cx.execute("""
            SELECT p.*, u.username, u.fullname, u.avatar, u.is_verified,
                   (SELECT COUNT(*) FROM likes WHERE post_id=p.id) AS like_count,
                   (SELECT react_type FROM likes WHERE post_id=p.id AND user_id=?) AS my_react
            FROM saved_posts sp JOIN posts p ON p.id=sp.post_id
            JOIN users u ON p.user_id=u.id WHERE sp.user_id=?
            ORDER BY sp.saved_at DESC
        """, (uid, uid)).fetchall()
    return render_template('saved.html', u=get_user(), posts=posts)


# ══════════════════════════════════════════════════════════════
#  TASKS (redirect - tasks removed, show earning guide)
# ══════════════════════════════════════════════════════════════
@app.route('/tasks')
@login_required
def tasks():
    return render_template('tasks.html', u=get_user())

# ══════════════════════════════════════════════════════════════
#  AFFILIATE SYSTEM
# ══════════════════════════════════════════════════════════════
@app.route('/affiliate')
@login_required
def affiliate():
    uid = session['user_id']
    with db() as cx:
        u = get_user(uid)
        # All referrals
        referrals = cx.execute("""
            SELECT u2.id, u2.username, u2.fullname, u2.avatar, u2.joined_at,
                   u2.activity_days, u2.last_seen,
                   CASE WHEN ae.status='paid' THEN 1 ELSE 0 END AS paid,
                   ae.earned_at
            FROM users u2
            LEFT JOIN affiliate_earnings ae ON ae.referred_id=u2.id AND ae.referrer_id=?
            WHERE u2.referred_by=?
            ORDER BY u2.joined_at DESC
        """, (uid, uid)).fetchall()

        total_referrals  = len(referrals)
        paid_count       = sum(1 for r in referrals if r['paid'])
        pending_count    = total_referrals - paid_count
        req_days         = int(get_setting('affiliate_days') or 10)
        reward_per_ref   = float(get_setting('affiliate_reward') or 0.25)
        total_earned     = u['affiliate_total'] or 0.0
        pending_balance  = u['affiliate_balance'] or 0.0

        history = cx.execute("""
            SELECT ae.*, u2.username, u2.fullname FROM affiliate_earnings ae
            JOIN users u2 ON u2.id=ae.referred_id
            WHERE ae.referrer_id=? ORDER BY ae.earned_at DESC
        """, (uid,)).fetchall()

    ref_link = f"{request.host_url}register?ref={u['ref_code']}"
    return render_template('affiliate.html', u=u, referrals=referrals,
        total_referrals=total_referrals, paid_count=paid_count,
        pending_count=pending_count, req_days=req_days,
        reward_per_ref=reward_per_ref, total_earned=total_earned,
        pending_balance=pending_balance, history=history, ref_link=ref_link)

@app.route('/affiliate/transfer', methods=['POST'])
@login_required
def affiliate_transfer():
    """Transfer affiliate balance to main ruble balance"""
    uid = session['user_id']
    with db() as cx:
        u = cx.execute("SELECT affiliate_balance FROM users WHERE id=?", (uid,)).fetchone()
        bal = u['affiliate_balance'] or 0.0
        if bal <= 0:
            flash('No affiliate balance to transfer.', 'warning')
            return redirect(url_for('affiliate'))
        cx.execute("UPDATE users SET rub_balance=rub_balance+?, affiliate_balance=0 WHERE id=?",
                   (bal, uid))
        cx.commit()
    flash(f'₽{bal:.2f} transferred from affiliate balance to your wallet!', 'success')
    return redirect(url_for('wallet'))

# ══════════════════════════════════════════════════════════════
#  ADMIN
# ══════════════════════════════════════════════════════════════
@app.route('/admin')
@admin_required
def admin_panel():
    with db() as cx:
        stats = {
            'users':    cx.execute("SELECT COUNT(*) c FROM users").fetchone()['c'],
            'posts':    cx.execute("SELECT COUNT(*) c FROM posts").fetchone()['c'],
            'visits':   cx.execute("SELECT COUNT(*) c FROM visits").fetchone()['c'],
            'groups':   cx.execute("SELECT COUNT(*) c FROM groups").fetchone()['c'],
            'msgs':     cx.execute("SELECT COUNT(*) c FROM messages").fetchone()['c'],
            'pending_w':cx.execute("SELECT COUNT(*) c FROM withdrawals WHERE status='pending'").fetchone()['c'],
            'reports':  cx.execute("SELECT COUNT(*) c FROM reports").fetchone()['c'],
        }
        recent_users = cx.execute("""
            SELECT users.*,
                (SELECT COUNT(*) FROM posts WHERE user_id=users.id) pc,
                (SELECT COUNT(*) FROM visits WHERE visitor_id=users.id) vc
            FROM users ORDER BY joined_at DESC LIMIT 20
        """).fetchall()
        withdrawals = cx.execute("""SELECT w.*, u.username FROM withdrawals w
            JOIN users u ON w.user_id=u.id ORDER BY requested_at DESC LIMIT 30""").fetchall()
        settings = cx.execute("SELECT * FROM settings").fetchall()
        reports = cx.execute("""SELECT r.*, u.username as reporter FROM reports r
            JOIN users u ON r.reporter_id=u.id ORDER BY created_at DESC LIMIT 20""").fetchall()
        # Affiliate stats
        try:
            aff_stats = {
                'total_paid':   cx.execute("SELECT COUNT(*) c FROM affiliate_earnings WHERE status='paid'").fetchone()['c'],
                'total_amount': cx.execute("SELECT COALESCE(SUM(amount),0) s FROM affiliate_earnings WHERE status='paid'").fetchone()['s'],
                'pending':      cx.execute("SELECT COUNT(*) c FROM affiliate_earnings WHERE status='pending'").fetchone()['c'],
            }
            affiliate_history = cx.execute("""
                SELECT ae.*, u1.username AS referrer_name, u2.username AS referred_name
                FROM affiliate_earnings ae
                JOIN users u1 ON u1.id=ae.referrer_id
                JOIN users u2 ON u2.id=ae.referred_id
                ORDER BY ae.earned_at DESC LIMIT 30
            """).fetchall()
        except:
            aff_stats = {'total_paid':0,'total_amount':0,'pending':0}
            affiliate_history = []
    return render_template('admin.html', u=get_user(), stats=stats, recent_users=recent_users,
                           withdrawals=withdrawals, settings=settings, reports=reports,
                           aff_stats=aff_stats, affiliate_history=affiliate_history)

@app.route('/admin/user/<action>/<int:uid>')
@admin_required
def admin_user(action, uid):
    with db() as cx:
        if action == 'ban':     cx.execute("UPDATE users SET is_banned=1 WHERE id=?", (uid,))
        elif action == 'unban': cx.execute("UPDATE users SET is_banned=0 WHERE id=?", (uid,))
        elif action == 'verify':cx.execute("UPDATE users SET is_verified=1 WHERE id=?", (uid,))
        elif action == 'delete':cx.execute("DELETE FROM users WHERE id=? AND is_admin=0", (uid,))
        cx.commit()
    return redirect(url_for('admin_panel'))

@app.route('/admin/withdraw/<int:wid>/<action>')
@admin_required
def admin_withdraw(wid, action):
    with db() as cx:
        w = cx.execute("SELECT * FROM withdrawals WHERE id=?", (wid,)).fetchone()
        if w:
            cx.execute("UPDATE withdrawals SET status=?, processed_at=datetime('now') WHERE id=?", (action+'d', wid))
            if action == 'reject':
                cx.execute("UPDATE users SET rub_balance=rub_balance+? WHERE id=?", (w['amount'], w['user_id']))
                push_notif(w['user_id'], 0, 'withdraw', wid, f'❌ Withdrawal ₽{w["amount"]} rejected. Balance refunded.')
            else:
                push_notif(w['user_id'], 0, 'withdraw', wid, f'✅ Withdrawal ₽{w["amount"]} approved to Payeer!')
        cx.commit()
    return redirect(url_for('admin_panel'))

@app.route('/admin/settings', methods=['POST'])
@admin_required
def admin_settings():
    with db() as cx:
        for k in ['site_name','site_tagline','points_per_visit','points_per_post',
                  'points_per_like','points_per_comment','points_to_rub','min_withdraw',
                  'visit_duration','affiliate_reward','affiliate_days']:
            v = request.form.get(k,'')
            cx.execute("UPDATE settings SET value=? WHERE key=?", (v, k))
        cx.commit()
    flash('Settings updated!', 'success')
    return redirect(url_for('admin_panel'))

# ══════════════════════════════════════════════════════════════
# Initialize DB on startup (for gunicorn)
try:
    init_db()
except Exception as e:
    print(f'DB init warning: {e}')

if __name__ == '__main__':
    init_db()
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=False, host='0.0.0.0', port=port)
