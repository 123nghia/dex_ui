# Sổ Cái BTC - Bitcoin Ledger

Ứng dụng web quản lý sổ cái giao dịch Bitcoin với giao diện đẹp và dữ liệu giá thật.

## Tính năng

- ✅ Quản lý giao dịch mua/bán BTC
- ✅ Tính toán lãi/lỗ đã thực hiện và chưa thực hiện (FIFO)
- ✅ Hiển thị giá BTC real-time từ CoinGecko API
- ✅ Dashboard với thống kê chi tiết
- ✅ Giao diện đẹp, responsive
- ✅ SQLite database lưu trữ dữ liệu

## Cài đặt

1. Cài đặt Python dependencies:
```bash
pip install -r requirements.txt
```

## Chạy ứng dụng

```bash
uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

Sau đó mở trình duyệt và truy cập: http://localhost:8000

## Cấu trúc

- `app.py` - Backend FastAPI
- `index.html` - Frontend HTML
- `static/style.css` - CSS styles
- `static/script.js` - JavaScript logic
- `btc_ledger.db` - SQLite database (tự động tạo)

## API Endpoints

- `GET /api/transactions` - Lấy danh sách giao dịch
- `POST /api/transactions` - Thêm giao dịch mới
- `DELETE /api/transactions/{id}` - Xóa giao dịch
- `GET /api/price` - Lấy giá BTC hiện tại
- `GET /api/stats` - Lấy thống kê holdings và PnL

## Sử dụng

1. **Thêm giao dịch**: Điền form và nhấn "Thêm Giao Dịch"
2. **Xem thống kê**: Dashboard tự động cập nhật
3. **Xóa giao dịch**: Nhấn nút "Xóa" trong bảng giao dịch
4. **Dùng giá hiện tại**: Nhấn nút "Dùng giá hiện tại" khi thêm giao dịch

