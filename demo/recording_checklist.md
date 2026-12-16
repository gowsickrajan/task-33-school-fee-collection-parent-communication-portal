# Demo Video Recording Checklist

**Status:** Script, live application, and 8 UI screenshots are prepared. Video file itself is **not** pre-recorded in this environment because no screen-capture/audio hardware stream was recorded automatically; use this checklist to record the 2-minute walkthrough cleanly.

## Pre-Recording Setup
- [ ] Start the backend server: `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`
- [ ] Verify database is seeded with 1,800 synthetic students: `python database/seed.py`
- [ ] Open `http://127.0.0.1:8000` in a clean browser window (1280×720 or 1920×1080, 100% zoom)
- [ ] Close unrelated browser tabs and silence desktop notifications
- [ ] Test microphone audio clarity before recording

## Shot-by-Shot Verification
- [ ] **0:00–0:20** Show login page, click **Principal (Full)** demo credential button, sign in
- [ ] **0:20–0:40** Hover over KPI cards (1,800 students, collection, pending, late %) and SVG charts
- [ ] **0:40–0:55** Navigate to **Student Management** and search/filter Class X
- [ ] **0:55–1:25** Open **Fee & UPI Management** → click **UPI Demo** → generate QR (`PENDING`) → click **Confirm Payment Success** → open **PDF Receipt**
- [ ] **1:25–1:45** Open **Unpaid Fee Report** (show CSV/PDF export) → open **Parent Communication** (show 160-char SMS preview & Delivery Log)
- [ ] **1:45–2:00** Switch to **Parent Portal** (`CBSE-2026-0080` / `0080`), resize to mobile width, and show `/lite` Basic-Phone Lite view

## Post-Recording Check
- [ ] Total runtime is between 1:50 and 2:10
- [ ] Sandbox/Demo UPI and Mock SMS disclaimers are clearly visible and stated
- [ ] No real student names, phone numbers, or secrets appear anywhere on screen
