// TCS Sovereign — Interactive UI Enhancements (Sidebar Drawer, Tom Select Custom Dropdowns, Instant Table Filtering, Password Toggle)

function formatGmdAmount(raw) {
    const val = parseFloat(raw || '0');
    if (Number.isNaN(val)) return 'GMD 0.00';
    const sign = val < 0 ? '-' : '';
    return sign + 'GMD ' + Math.abs(val).toLocaleString('en-US', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    });
}

function escapeHtml(str) {
    return String(str ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
}

window.tcsUpdateBalance = function (selectId, targetId) {
    const selectEl = document.getElementById(selectId);
    const targetEl = document.getElementById(targetId);
    if (!selectEl || !targetEl) return;

    let rawBalance = '0';
    if (selectEl._tcsBalances && Object.prototype.hasOwnProperty.call(selectEl._tcsBalances, selectEl.value)) {
        rawBalance = selectEl._tcsBalances[selectEl.value];
    } else if (selectEl.selectedIndex >= 0 && selectEl.options[selectEl.selectedIndex]) {
        rawBalance = selectEl.options[selectEl.selectedIndex].getAttribute('data-balance') || '0';
    }
    targetEl.value = formatGmdAmount(rawBalance);
};

window.initTcsSelects = function (root) {
    if (typeof TomSelect === 'undefined') return;
    const scope = root || document;

    scope.querySelectorAll('select.form-select').forEach(function (selectEl) {
        if (selectEl.tomselect) return;

        // Snapshot rich option metadata before TomSelect transforms native <option> nodes
        const balanceMap = {};
        const ownerMap = {};
        let hasBalances = false;

        Array.from(selectEl.options).forEach(function (opt) {
            if (opt.hasAttribute('data-balance')) {
                hasBalances = true;
                balanceMap[opt.value] = opt.getAttribute('data-balance') || '0';
                ownerMap[opt.value] = opt.getAttribute('data-owner') || opt.textContent.split('—')[0].trim();
            }
        });

        selectEl._tcsBalances = balanceMap;

        const optionCount = selectEl.options.length;
        const isSearchable = hasBalances || optionCount > 5 || selectEl.hasAttribute('data-searchable');

        const config = {
            create: false,
            allowEmptyOption: true,
            dropdownParent: 'body',
            searchField: ['text'],
            controlInput: isSearchable ? '<input type="text" autocomplete="off" size="1" />' : null
        };

        if (hasBalances) {
            const renderRichRow = function (data, esc) {
                const val = String(data.value ?? '');
                const owner = ownerMap[val] || data.text;
                const rawBal = balanceMap[val];
                if (typeof rawBal === 'undefined') {
                    return '<div>' + esc(data.text) + '</div>';
                }
                const isNeg = parseFloat(rawBal) < 0;
                const pillCls = isNeg ? 'tcs-ts-balance tcs-ts-balance-neg' : 'tcs-ts-balance';
                return (
                    '<div class="d-flex align-items-center justify-content-between w-100 gap-2">' +
                        '<span class="text-truncate fw-medium">' + escapeHtml(owner) + '</span>' +
                        '<span class="' + pillCls + '">' + escapeHtml(formatGmdAmount(rawBal)) + '</span>' +
                    '</div>'
                );
            };

            config.render = {
                option: renderRichRow,
                item: renderRichRow
            };
        }

        const ts = new TomSelect(selectEl, config);

        // Preserve compact sizing modifier on wrapper
        if (selectEl.classList.contains('form-select-sm')) {
            ts.wrapper.classList.add('form-select-sm');
        }
    });
};

document.addEventListener('DOMContentLoaded', function () {
    // 1. Mobile Sidebar Drawer Toggle
    const sidebarToggle = document.getElementById('tcsSidebarToggle');
    const sidebarBackdrop = document.getElementById('tcsSidebarBackdrop');

    if (sidebarToggle) {
        sidebarToggle.addEventListener('click', function () {
            document.body.classList.toggle('tcs-sidebar-open');
        });
    }

    if (sidebarBackdrop) {
        sidebarBackdrop.addEventListener('click', function () {
            document.body.classList.remove('tcs-sidebar-open');
        });
    }

    // 2. Initialize Tom Select across all native <select class="form-select"> controls
    window.initTcsSelects(document);

    // 3. Live Instant Table Search ([data-tcs-table-search="targetTableId"])
    document.querySelectorAll('[data-tcs-table-search]').forEach(function (input) {
        const targetId = input.getAttribute('data-tcs-table-search');
        const table = document.getElementById(targetId);
        if (!table) return;

        const countBadge = document.querySelector('[data-tcs-table-count="' + targetId + '"]');
        const rows = Array.from(table.querySelectorAll('tbody tr')).filter(function (row) {
            return !row.hasAttribute('data-tcs-empty-row');
        });

        input.addEventListener('input', function () {
            const query = input.value.trim().toLowerCase();
            let visible = 0;

            rows.forEach(function (row) {
                const match = !query || row.textContent.toLowerCase().includes(query);
                row.style.display = match ? '' : 'none';
                if (match) visible++;
            });

            if (countBadge) {
                countBadge.textContent = visible + (visible === 1 ? ' record' : ' records');
            }
        });
    });

    // 4. Inline Row Editor Collapse Toggle ([data-tcs-toggle-edit="targetId"])
    document.querySelectorAll('[data-tcs-toggle-edit]').forEach(function (btn) {
        btn.addEventListener('click', function () {
            const targetId = btn.getAttribute('data-tcs-toggle-edit');
            const target = document.getElementById(targetId);
            if (!target) return;
            target.classList.toggle('d-none');
            if (!target.classList.contains('d-none')) {
                window.initTcsSelects(target);
            }
        });
    });

    // 5. Password Visibility Toggle ([data-tcs-toggle-password="inputId"])
    document.querySelectorAll('[data-tcs-toggle-password]').forEach(function (btn) {
        btn.addEventListener('click', function () {
            const targetId = btn.getAttribute('data-tcs-toggle-password');
            const input = document.getElementById(targetId);
            if (!input) return;
            const isPassword = input.type === 'password';
            input.type = isPassword ? 'text' : 'password';
            btn.setAttribute('aria-pressed', isPassword ? 'true' : 'false');
        });
    });
});
