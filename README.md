# ZF Social — Complete Social Media + Traffic Exchange Platform

## 🚀 Quick Start

```bash
pip install flask
python app.py
```
Open: **http://localhost:5000**

---

## 🔑 Login Credentials

| User     | Password   | Role  |
|----------|------------|-------|
| admin    | admin123   | Admin |
| ahmed    | demo123    | User  |
| sara     | demo123    | User  |
| bilal    | demo123    | User  |
| zara     | demo123    | User  |
| usman    | demo123    | User  |

---

## 💰 Points System

| Action        | Points |
|---------------|--------|
| Create Post   | +15 pts |
| Like a Post   | +5 pts  |
| Comment       | +10 pts |
| Site Visit    | +1 pt   |
| Referral      | +100 pts|

**1,000 Points = ₽1.00 Ruble**
**Minimum Withdrawal = ₽50 via Payeer**

---

## ✅ Features

### Social Media
- 📰 News Feed (posts, photos, feelings, location)
- 📖 Stories (24-hour auto-expire)
- 👍 Emoji Reactions (Like, Love, Haha, Wow, Sad, Angry)
- 💬 Comments with nested replies
- 👥 Friends System (send/accept/decline/unfriend)
- 👣 Follow / Unfollow system
- 💌 Private Messenger (real-time polling, no refresh)
- 🏘️ Groups & Communities (create/join/post)
- 🔔 Notifications (live count update)
- 👤 User Profiles (avatar, cover photo, bio, stats)
- 🔍 Search (people, posts, groups)
- 🔖 Save/Bookmark Posts
- 🚩 Report Posts
- 🌙☀️ Dark / Light Mode Toggle

### Earning Platform
- 🌐 Traffic Exchange (surf sites, earn points)
- ⏱️ 30-second timer with auto-next site
- 🌍 Add your website to exchange network
- 💰 Wallet — convert points to ₽ Rubles
- 💳 Payeer Withdrawal system
- 📋 Tasks & Daily Bonuses
- 🎁 Referral Program

### Admin Panel
- 👤 User management (ban/unban/verify/delete)
- 💸 Withdrawal approval/rejection
- ⚙️ Platform settings (points rates, visit duration)
- 🚩 Reports management
- 📊 Full statistics dashboard

---

## 📁 Project Structure

```
we2chat/
├── app.py              ← Complete Flask backend (~1300 lines)
├── requirements.txt    ← flask
├── README.md
├── zfsocial.db         ← SQLite database (auto-created)
├── static/
│   └── uploads/        ← User uploaded images (auto-created)
└── templates/          ← 22 HTML templates
    ├── base.html        ← Main layout + sidebar + dark/light mode
    ├── landing.html     ← Public homepage
    ├── auth.html        ← Login + Register (combined)
    ├── feed.html        ← News feed + stories + compose
    ├── profile.html     ← User profile page
    ├── edit_profile.html
    ├── messages.html    ← Messenger/Chat
    ├── friends.html     ← Friends management
    ├── groups.html      ← Groups list
    ├── group_create.html
    ├── group_view.html
    ├── notifications.html
    ├── search.html
    ├── post_detail.html
    ├── saved.html
    ├── traffic.html     ← Traffic exchange dashboard
    ├── surf.html        ← Website surfing with timer
    ├── add_site.html
    ├── wallet.html      ← Points & Payeer withdrawal
    ├── tasks.html
    ├── members.html     ← All joined users page
    └── admin.html       ← Admin panel
```
