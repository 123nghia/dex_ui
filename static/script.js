const API_BASE = '';

// Load data on page load
document.addEventListener('DOMContentLoaded', () => {
    loadTransactions();
    loadStats();
    loadPrice();
    loadOrderbook();
    setInterval(loadPrice, 30000); // Refresh price every 30 seconds
    setInterval(loadStats, 10000); // Refresh stats every 10 seconds
    setInterval(loadOrderbook, 2000); // Refresh orderbook every 2 seconds
    
    // Set default date to now
    const now = new Date();
    now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
    document.getElementById('date').value = now.toISOString().slice(0, 16);
    // init Simple Mode price label
    updateSimplePriceLabel();
});

// Tabs for history/orderbook
document.addEventListener('click', (e) => {
    if (e.target.classList.contains('tab')) {
        document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
        e.target.classList.add('active');
        const tab = e.target.getAttribute('data-tab');
        document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));
        document.getElementById(`tab-${tab}`).classList.add('active');
    }
});

// Depth range
document.addEventListener('input', (e) => {
    if (e.target.id === 'depthRange') {
        document.getElementById('depthValue').textContent = e.target.value;
        loadOrderbook();
    }
});

// Form submission
document.getElementById('transactionForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const tx = {
        date: document.getElementById('date').value + ':00',
        side: document.getElementById('side').value,
        quantity_btc: parseFloat(document.getElementById('quantityBtc').value),
        price_usd: parseFloat(document.getElementById('priceUsd').value),
        fee_usd: parseFloat(document.getElementById('feeUsd').value) || 0,
        note: document.getElementById('note').value || ''
    };
    
    try {
        const response = await fetch(`${API_BASE}/api/transactions`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(tx)
        });
        
        if (response.ok) {
            document.getElementById('transactionForm').reset();
            const now = new Date();
            now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
            document.getElementById('date').value = now.toISOString().slice(0, 16);
            loadTransactions();
            loadStats();
        } else {
            alert('Lỗi khi thêm giao dịch');
        }
    } catch (error) {
        console.error(error);
        alert('Lỗi kết nối');
    }
});

// Load transactions
async function loadTransactions() {
    try {
        const response = await fetch(`${API_BASE}/api/transactions`);
        const transactions = await response.json();
        
        const tbody = document.getElementById('transactionsBody');
        tbody.innerHTML = '';
        
        if (transactions.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" style="text-align: center; padding: 40px; color: #999;">Chưa có giao dịch nào</td></tr>';
            return;
        }
        
        transactions.forEach(tx => {
            const row = document.createElement('tr');
            const date = new Date(tx.date);
            const dateStr = date.toLocaleString('vi-VN');
            const total = tx.side === 'buy' 
                ? (tx.quantity_btc * tx.price_usd + tx.fee_usd)
                : (tx.quantity_btc * tx.price_usd - tx.fee_usd);
            
            row.innerHTML = `
                <td>${dateStr}</td>
                <td><span class="side-${tx.side}">${tx.side === 'buy' ? 'Mua' : 'Bán'}</span></td>
                <td>${tx.quantity_btc.toFixed(8)}</td>
                <td>$${tx.price_usd.toFixed(2)}</td>
                <td>$${tx.fee_usd.toFixed(2)}</td>
                <td>$${total.toFixed(2)}</td>
                <td>${tx.note || '-'}</td>
                <td><button class="btn-delete" onclick="deleteTransaction(${tx.id})">Xóa</button></td>
            `;
            tbody.appendChild(row);
        });
    } catch (error) {
        console.error(error);
    }
}

// Delete transaction
async function deleteTransaction(id) {
    if (!confirm('Bạn có chắc muốn xóa giao dịch này?')) return;
    
    try {
        const response = await fetch(`${API_BASE}/api/transactions/${id}`, {
            method: 'DELETE'
        });
        
        if (response.ok) {
            loadTransactions();
            loadStats();
        } else {
            alert('Lỗi khi xóa giao dịch');
        }
    } catch (error) {
        console.error(error);
        alert('Lỗi kết nối');
    }
}

// Load stats
async function loadStats() {
    try {
        const response = await fetch(`${API_BASE}/api/stats`);
        const stats = await response.json();
        
        document.getElementById('holdingsBtc').textContent = stats.holdings_btc.toFixed(8) + ' BTC';
        document.getElementById('avgCost').textContent = '$' + stats.average_cost_usd.toFixed(2);
        
        const realizedEl = document.getElementById('realizedPnl');
        realizedEl.textContent = '$' + stats.realized_pnl_usd.toFixed(2);
        realizedEl.style.color = stats.realized_pnl_usd >= 0 ? '#10b981' : '#ef4444';
        
        const unrealizedEl = document.getElementById('unrealizedPnl');
        unrealizedEl.textContent = '$' + stats.unrealized_pnl_usd.toFixed(2);
        unrealizedEl.style.color = stats.unrealized_pnl_usd >= 0 ? '#10b981' : '#ef4444';
        
        document.getElementById('totalValue').textContent = '$' + stats.total_value_usd.toFixed(2);
    } catch (error) {
        console.error(error);
    }
}

// Load current price
async function loadPrice() {
    try {
        const response = await fetch(`${API_BASE}/api/price`);
        const priceData = await response.json();
        
        document.getElementById('currentPrice').textContent = '$' + priceData.price_usd.toLocaleString('en-US', {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        });
        
        const changeEl = document.getElementById('priceChange');
        const change = priceData.change_24h || 0;
        changeEl.textContent = (change >= 0 ? '+' : '') + change.toFixed(2) + '%';
        changeEl.className = 'price-change ' + (change >= 0 ? 'positive' : 'negative');
    } catch (error) {
        console.error(error);
    }
}

// Refresh price manually
function refreshPrice() {
    loadPrice();
    loadStats();
    updateSimplePriceLabel();
}

// Use current price in form
async function useCurrentPrice() {
    try {
        const response = await fetch(`${API_BASE}/api/price`);
        const priceData = await response.json();
        if (priceData.price_usd > 0) {
            document.getElementById('priceUsd').value = priceData.price_usd.toFixed(2);
        }
    } catch (error) {
        console.error(error);
        alert('Không thể lấy giá hiện tại');
    }
}

// Load orderbook
async function loadOrderbook() {
    const slider = document.getElementById('depthRange');
    const limit = slider ? parseInt(slider.value) : 20;
    try {
        const response = await fetch(`${API_BASE}/api/orderbook?limit=${limit}`);
        if (!response.ok) return;
        const ob = await response.json();
        const asksBody = document.getElementById('asksBody');
        const bidsBody = document.getElementById('bidsBody');
        if (!asksBody || !bidsBody) return;
        asksBody.innerHTML = '';
        bidsBody.innerHTML = '';
        
        // Asks: highest price at top like in many UIs
        const asks = ob.asks.slice().sort((a,b) => b[0]-a[0]);
        let askCum = 0;
        asks.forEach(([price, qty]) => {
            const total = price * qty; askCum += total;
            const tr = document.createElement('tr'); tr.className = 'ask';
            tr.innerHTML = `<td>${price.toLocaleString('en-US', {minimumFractionDigits:1})}</td>`+
                           `<td>${(qty*price).toLocaleString('en-US', {maximumFractionDigits:1})}</td>`+
                           `<td>${askCum.toLocaleString('en-US', {maximumFractionDigits:1})}</td>`;
            asksBody.appendChild(tr);
        });
        
        // Bids: highest price at top
        const bids = ob.bids.slice().sort((a,b) => b[0]-a[0]);
        let bidCum = 0;
        bids.forEach(([price, qty]) => {
            const total = price * qty; bidCum += total;
            const tr = document.createElement('tr'); tr.className = 'bid';
            tr.innerHTML = `<td>${price.toLocaleString('en-US', {minimumFractionDigits:1})}</td>`+
                           `<td>${(qty*price).toLocaleString('en-US', {maximumFractionDigits:1})}</td>`+
                           `<td>${bidCum.toLocaleString('en-US', {maximumFractionDigits:1})}</td>`;
            bidsBody.appendChild(tr);
        });
    } catch (e) {
        // silent fail
    }
}

// -------- Simple Mode --------
let simpleSide = 'buy';
let proSide = 'buy';
let proPriceMode = 'current';

function toggleSimpleMode() {
    const checked = document.getElementById('simpleModeToggle').checked;
    document.getElementById('simplePanel').style.display = checked ? 'block' : 'none';
    document.getElementById('advancedPanel').style.display = checked ? 'none' : 'block';
}

function setSimpleSide(side) {
    simpleSide = side;
    document.getElementById('simpleBuy').classList.toggle('active', side === 'buy');
    document.getElementById('simpleSell').classList.toggle('active', side === 'sell');
}

async function updateSimplePriceLabel() {
    try {
        const response = await fetch(`${API_BASE}/api/price`);
        const priceData = await response.json();
        const el = document.getElementById('simplePrice');
        if (el && priceData.price_usd) {
            el.textContent = '$' + priceData.price_usd.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
        }
    } catch {}
}

function fillSimplePrice() {
    updateSimplePriceLabel();
}

async function simpleTrade() {
    // Use current price, qty only, minimal note "simple"
    try {
        const priceRes = await fetch(`${API_BASE}/api/price`);
        const pd = await priceRes.json();
        const qty = parseFloat(document.getElementById('simpleQty').value);
        if (!qty || qty <= 0) { alert('Nhập số lượng > 0'); return; }
        const body = {
            date: new Date().toISOString(),
            side: simpleSide,
            quantity_btc: qty,
            price_usd: pd.price_usd || 0,
            fee_usd: 0,
            note: 'simple'
        };
        const res = await fetch(`${API_BASE}/api/transactions`, {
            method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(body)
        });
        if (res.ok) {
            document.getElementById('simpleQty').value = '';
            loadTransactions();
            loadStats();
        } else {
            alert('Không thể tạo giao dịch');
        }
    } catch (e) { console.error(e); alert('Lỗi kết nối'); }
}

// -------- Pro Mode --------
function toggleProMode() {
    const checked = document.getElementById('proModeToggle').checked;
    document.getElementById('proPanel').style.display = checked ? 'block' : 'none';
    // hide others when pro on
    if (checked) {
        document.getElementById('simplePanel').style.display = 'none';
        document.getElementById('advancedPanel').style.display = 'none';
        document.getElementById('simpleModeToggle').checked = false;
    } else {
        document.getElementById('advancedPanel').style.display = 'block';
    }
}

function setProSide(side) {
    proSide = side;
    document.getElementById('proBuy').classList.toggle('active', side === 'buy');
    document.getElementById('proSell').classList.toggle('active', side === 'sell');
    document.getElementById('proAlt').classList.toggle('active', side === 'alternate');
}

function setProPriceMode(mode) {
    proPriceMode = mode;
    document.getElementById('proPriceCurrent').classList.toggle('active', mode === 'current');
    document.getElementById('proPriceManual').classList.toggle('active', mode === 'manual');
    document.getElementById('proManualPrice').style.display = mode === 'manual' ? 'block' : 'none';
}

async function startProBatch() {
    const qty = parseFloat(document.getElementById('proQty').value);
    if (!qty || qty <= 0) { alert('Nhập số lượng > 0'); return; }
    const fee = parseFloat(document.getElementById('proFee').value) || 0;
    const repeat = Math.max(1, parseInt(document.getElementById('proRepeat').value || '1'));
    const interval = Math.max(0, parseInt(document.getElementById('proInterval').value || '0'));
    const note = document.getElementById('proNote').value || 'pro';
    const manualPrice = parseFloat(document.getElementById('proManualPrice').value || '0');
    const btn = document.getElementById('proStartBtn');
    btn.disabled = true; btn.textContent = 'Đang chạy...';
    let side = proSide === 'alternate' ? 'buy' : proSide;
    for (let i = 0; i < repeat; i++) {
        try {
            let price = manualPrice;
            if (proPriceMode === 'current' || !price) {
                const r = await fetch(`${API_BASE}/api/price`);
                const pd = await r.json();
                price = pd.price_usd || 0;
            }
            const body = { date: new Date().toISOString(), side, quantity_btc: qty, price_usd: price, fee_usd: fee, note };
            await fetch(`${API_BASE}/api/transactions`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(body) });
            if (proSide === 'alternate') side = (side === 'buy') ? 'sell' : 'buy';
            await new Promise(res => setTimeout(res, interval));
        } catch (e) { console.error(e); }
    }
    btn.disabled = false; btn.textContent = 'Bắt đầu (mô phỏng)';
    loadTransactions();
    loadStats();
}

// Shop removed

