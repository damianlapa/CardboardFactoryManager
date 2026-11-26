(() => {
    'use strict';
    const root = document.getElementById('quotationEditor');
    if (!root) return;
    const rows = document.getElementById('itemRows');
    const tableForm = document.getElementById('quotationItems');
    const total = document.getElementById('id_items-TOTAL_FORMS');
    const initial = Number(document.getElementById('id_items-INITIAL_FORMS').value);
    const stations = JSON.parse(document.getElementById('workstationsData').textContent);
    const field = (row, name) => row.querySelector(`[name$="-${name}"]`);
    const workValue = row => {
        try { const v = JSON.parse(field(row, 'work_entries').value || '[]'); return Array.isArray(v) ? v : []; }
        catch { return []; }
    };
    let dirty = false;
    const markDirty = () => { dirty = true; document.getElementById('saveStatus').textContent = 'Masz niezapisane zmiany.'; };
    function refreshRows() {
        const list = [...rows.querySelectorAll('[data-item]')];
        list.forEach((row, i) => {
            row.querySelector('[data-number]').textContent = String(i + 1);
            const count = workValue(row).length;
            updateSheetPrice(row);
            updatePrintBadge(row);
            scheduleFinalPrice(row);

row.querySelector('[data-work]').title = (
    `Kalkulator godzin · wpisów: ${count}`
);

updateHoursState(row);
        });
        document.getElementById('emptyItems').hidden = list.length > 0;
        prepareFefco();
    }
    document.getElementById('addItem').addEventListener('click', () => {
        const i = Number(total.value);
        const fragment = document.getElementById('emptyItem').content.cloneNode(true);
        fragment.querySelectorAll('*').forEach(el => {
            ['id', 'name', 'for', 'aria-describedby'].forEach(attr => {
                if (el.hasAttribute(attr)) el.setAttribute(attr, el.getAttribute(attr).replaceAll('__prefix__', String(i)));
            });
        });
        rows.append(fragment); total.value = String(i + 1); refreshRows(); markDirty();
        rows.lastElementChild.querySelector('select')?.focus();
    });
    function removeDraft(row) {
        const err = row.nextElementSibling;
        if (err?.classList.contains('qt-row-errors')) err.remove();
        row.remove();
        [...rows.querySelectorAll('[data-item]')].forEach((current, index) => {
            if (index < initial) return;
            current.querySelectorAll('[name], [id], label[for]').forEach(el => {
                ['name', 'id', 'for'].forEach(attr => {
                    if (el.hasAttribute(attr)) el.setAttribute(attr, el.getAttribute(attr).replace(/items-\d+-/, `items-${index}-`));
                });
            });
        });
        total.value = String(rows.querySelectorAll('[data-item]').length); refreshRows(); markDirty();
    }
    tableForm.addEventListener('input', markDirty);
    tableForm.addEventListener('change', markDirty);
    tableForm.addEventListener('submit', event => {
        // Hidden material fields do not participate in native browser validation.
        const missing = [...rows.querySelectorAll('[data-item]')].find(row => !field(row, 'material').value);
        if (missing) {
            event.preventDefault();
            document.getElementById('saveStatus').textContent = 'Wybierz materiał w każdej pozycji.';
            missing.querySelector('[data-material]').focus();
        } else dirty = false;
    });
    window.addEventListener('beforeunload', event => { if (dirty) { event.preventDefault(); event.returnValue = ''; } });

    const materialModal = document.getElementById('materialModal');
    const workModal = document.getElementById('workModal');
    let activeMaterialRow = null, activeWorkRow = null;
    [materialModal, workModal].forEach(modal => modal.querySelectorAll('[data-close]').forEach(button => button.addEventListener('click', () => modal.close())));
    let selectedFlute = '';

document.querySelectorAll('[data-flute]').forEach(button => {
    button.addEventListener('click', () => {
        selectedFlute = button.dataset.flute;

        document.querySelectorAll('[data-flute]').forEach(item => {
            const active = item === button;

            item.classList.toggle('is-active', active);
            item.setAttribute('aria-pressed', String(active));
        });

        clearTimeout(debounce);
        loadMaterials();
    });
});

document.getElementById('materialGsm').addEventListener('input', () => {
    clearTimeout(debounce);

    debounce = setTimeout(() => {
        loadMaterials();
    }, 250);
});
    let page = 1, pages = 1, controller = null, debounce;
    async function loadMaterials(nextPage = 1) {
        page = nextPage;
        if (controller) controller.abort();
        controller = new AbortController();
        const status = document.getElementById('materialStatus');
        const results = document.getElementById('materialResults');
        results.replaceChildren(); status.textContent = 'Wczytywanie materiałów…';
        document.getElementById('materialPrevious').disabled = true;
        document.getElementById('materialNext').disabled = true;
        const url = new URL(root.dataset.materialsUrl, location.origin);
        url.searchParams.set('search', document.getElementById('materialQuery').value);
        url.searchParams.set('page', String(nextPage));url.searchParams.set('flute', selectedFlute);
        url.searchParams.set(
            'gsm',
            document.getElementById('materialGsm').value
        );
        try {
            const response = await fetch(url, {signal: controller.signal, headers: {'Accept': 'application/json'}});
            if (!response.ok || response.redirected) throw new Error('request');
            const data = await response.json();
            page = data.page; pages = data.pages;
            for (const item of data.rows) {
    const button = document.createElement('button');

    button.type = 'button';
    button.className = 'qt-material-choice';

    const title = document.createElement('strong');
    title.textContent = item.label;

    const meta = document.createElement('span');

    const priceDescription = item.price_per_1000_m2 === null
        ? 'Brak ceny — wpisz ją ręcznie po wyborze'
        : (
            `Cena od: ${item.price_per_1000_m2} PLN/1000 m²` +
            ` · Próg: ${item.price_range}`
        );

    meta.textContent = (
        `${priceDescription} · ` +
        `Cennik: ${item.date_start} – ` +
        `${item.date_end || 'bez daty końcowej'}`
    );

    button.append(title, meta);

    button.addEventListener('click', () => {
        field(activeMaterialRow, 'material').value = item.id;

        const materialButton = (
            activeMaterialRow.querySelector('[data-material]')
        );

        materialButton.textContent = item.index;
        materialButton.title = item.label;

        const priceInput = field(
            activeMaterialRow,
            'material_price'
        );

        priceInput.value = item.price_per_1000_m2 ?? '';
        updateSheetPrice(activeMaterialRow);

        calculateSheet(activeMaterialRow);

        markDirty();
        materialModal.close();
    });

    results.append(button);
}
            status.textContent = data.error || (
    data.count
        ? `Znaleziono: ${data.count} · Od najniższej ceny`
        : 'Brak pasujących materiałów.'
);
            document.getElementById('materialPage').textContent = `${page} / ${pages}`;
            document.getElementById('materialPrevious').disabled = page <= 1;
            document.getElementById('materialNext').disabled = page >= pages;
        } catch (error) {
            if (error.name !== 'AbortError') status.textContent = 'Nie udało się pobrać materiałów. Spróbuj ponownie lub sprawdź, czy jesteś zalogowany.';
        }
    }
    document.getElementById('materialSearch').addEventListener('submit', event => { event.preventDefault(); clearTimeout(debounce); loadMaterials(); });
    document.getElementById('materialQuery').addEventListener('input', () => { clearTimeout(debounce); debounce = setTimeout(() => loadMaterials(), 250); });
    document.getElementById('materialPrevious').addEventListener('click', () => loadMaterials(page - 1));
    document.getElementById('materialNext').addEventListener('click', () => loadMaterials(page + 1));

    function compactFefco(select) {
    const option = select.selectedOptions[0];

    if (!option || !option.value) return;

    option.textContent = (
        option.dataset.shortCode || option.textContent
    );

    select.title = option.dataset.fullLabel || '';
}

function prepareFefco() {
    rows.querySelectorAll(
        'select[name$="-packaging_type"]'
    ).forEach(select => {
        [...select.options].forEach(option => {
            if (!option.value) return;

            if (!option.dataset.fullLabel) {
                option.dataset.fullLabel = (
                    option.textContent.trim()
                );

                const match = (
                    option.dataset.fullLabel.match(
                        /(?:FEFCO\s*)?(\d{4})/i
                    )
                );

                option.dataset.shortCode = match
                    ? String(Number(match[1]))
                    : option.dataset.fullLabel;
            }
        });

        compactFefco(select);
    });
}

rows.addEventListener('focusin', event => {
    const select = event.target;

    if (!select.matches('select[name$="-packaging_type"]')) {
        return;
    }

    [...select.options].forEach(option => {
        if (option.dataset.fullLabel) {
            option.textContent = option.dataset.fullLabel;
        }
    });
});

rows.addEventListener('change', event => {
    if (
        event.target.matches(
            'select[name$="-packaging_type"]'
        )
    ) {
        compactFefco(event.target);
    }
});

rows.addEventListener('focusout', event => {
    if (
        event.target.matches(
            'select[name$="-packaging_type"]'
        )
    ) {
        compactFefco(event.target);
    }
});
    const workRows = document.getElementById('workRows');
    function addWork(entry = {}) {
        const row = document.createElement('tr');
        const select = document.createElement('select'); select.required = true; select.setAttribute('aria-label', 'Stanowisko');
        select.add(new Option('— Wybierz stanowisko —', ''));
        for (const station of stations) select.add(new Option(station.name, String(station.id)));
        select.value = entry.work_station ? String(entry.work_station) : '';
        const employees = document.createElement('input'); Object.assign(employees, {type: 'number', min: '1', step: '1', required: true, value: entry.employees ?? 1}); employees.setAttribute('aria-label', 'Liczba pracowników');
        const hours = document.createElement('input'); Object.assign(hours, {type: 'number', min: '0', max: '99999999.99', step: '0.01', required: true, value: entry.hours ?? '0.00'}); hours.setAttribute('aria-label', 'Liczba godzin');
        const remove = document.createElement('button'); remove.type = 'button'; remove.className = 'qt-remove'; remove.textContent = '×'; remove.setAttribute('aria-label', 'Usuń wpis godzin'); remove.addEventListener('click', () => row.remove());
        for (const control of [select, employees, hours, remove]) { const cell = row.insertCell(); cell.append(control); }
        workRows.append(row);
    }
    document.getElementById('addWork').addEventListener('click', () => addWork());
    document.getElementById('workEditor').addEventListener('submit', event => {
        event.preventDefault();
        const entries = [...workRows.rows].map(row => ({work_station: Number(row.querySelector('select').value), employees: Number(row.querySelector('input').value), hours: row.querySelectorAll('input')[1].value}));
        if (entries.length > 100) { document.getElementById('workStatus').textContent = 'Maksymalnie 100 wpisów w jednej pozycji.'; return; }
        field(activeWorkRow, 'work_entries').value = (
    JSON.stringify(entries)
);

// Sumowanie w setnych częściach godziny,
// aby uniknąć błędów zmiennoprzecinkowych.
const totalHundredths = entries.reduce(
    (sum, entry) => (
        sum
        + Math.round(Number(entry.hours) * 100)
        * Number(entry.employees)
    ),
    0
);

field(activeWorkRow, 'hours').value = (
    totalHundredths / 100
).toFixed(2);

field(activeWorkRow, 'hours_manual').value = 'False';

refreshRows();
markDirty();
workModal.close();
    });
    rows.addEventListener('click', event => {
        const row = event.target.closest('[data-item]'); if (!row) return;
        if (event.target.closest('[data-remove]')) { removeDraft(row); return; }
        if (event.target.closest('[data-material]')) {
            activeMaterialRow = row; clearTimeout(debounce); document.getElementById('materialQuery').value = '';
            materialModal.showModal(); loadMaterials();
        }
        if (event.target.closest('[data-work]')) {
            activeWorkRow = row; workRows.replaceChildren(); workValue(row).forEach(addWork);
            document.getElementById('workStatus').textContent = stations.length ? '' : 'Brak stanowisk produkcyjnych. Uzupełnij kartotekę stanowisk.';
            document.getElementById('addWork').disabled = !stations.length;
            workModal.showModal();
        }
    });
    function updateHoursState(row) {
    const manual = (
        String(field(row, 'hours_manual').value)
            .toLowerCase() === 'true'
    );

    row.querySelector('[data-hours-note]').hidden = !manual;

    row.querySelector('.qt-hours-control')
        .classList.toggle('is-manual', manual);
}

rows.addEventListener('input', event => {
    if (
        !event.target.matches(
            'input[name$="-hours"]'
        )
    ) {
        return;
    }

    const row = event.target.closest('[data-item]');

    field(row, 'hours_manual').value = 'True';

    updateHoursState(row);
    markDirty();
});
    const sheetTimers = new WeakMap();
const sheetRequests = new WeakMap();

const sheetSourceFields = new Set([
    'packaging_type',
    'width',
    'length',
    'height',
    'material',
    'products_per_sheet',
]);

async function calculateSheet(row) {
    clearTimeout(sheetTimers.get(row));

    cancelAutomaticProcess(row);

sheetRequests.get(row)?.abort();
sheetRequests.delete(row);

row.dataset.sheetPending = '1';

    if (!row.isConnected) return;

    const status = row.querySelector('[data-sheet-status]');

    const values = Object.fromEntries(
        [...sheetSourceFields].map(name => [
            name,
            field(row, name).value,
        ])
    );

    const complete = Object.entries(values).every(
    ([name, value]) => {
        const number = Number(value);

        return (
            value !== ''
            && Number.isFinite(number)
            && number > 0
            && (
                name === 'products_per_sheet'
                || Number.isInteger(number)
            )
        );
    }
);

    if (!complete) {
        status.textContent = (
            'Uzupełnij FEFCO, materiał i wymiary pudełka.'
        );
        row.dataset.sheetPending = '0';
        return;
    }

    const controller = new AbortController();

    sheetRequests.set(row, controller);

    status.textContent = 'Obliczanie arkusza…';

    try {
        const url = new URL(
            root.dataset.sheetUrl,
            location.origin
        );

        Object.entries(values).forEach(([name, value]) => {
            url.searchParams.set(name, value);
        });

        const response = await fetch(url, {
            signal: controller.signal,
            headers: {
                'Accept': 'application/json',
            },
        });

        if (!response.ok || response.redirected) {
            throw new Error('sheet-request');
        }

        const data = await response.json();

        if (
            !row.isConnected
            || sheetRequests.get(row) !== controller
            || controller.signal.aborted
        ) {
            return;
        }

        status.textContent = data.message || '';

        if (!data.ok) return;

        field(row, 'sheet_width').value = data.sheet_width;
        field(row, 'sheet_length').value = data.sheet_length;
        field(row, 'products_per_sheet').value = (
            data.products_per_sheet
        );
        updateSheetPrice(row);
        field(row, 'sheet_die_margin').value = 'False';

row.dataset.sheetPending = '0';

calculateProcess(row);

        markDirty();

    } catch (error) {
        if (
            error.name !== 'AbortError'
            && row.isConnected
            && sheetRequests.get(row) === controller
        ) {
            status.textContent = (
                'Nie udało się obliczyć arkusza. '
                + 'Spróbuj ponownie.'
            );
        }
    }
    finally {
    if (sheetRequests.get(row) === controller) {
        row.dataset.sheetPending = '0';
    }
}
}

function scheduleSheetCalculation(event) {
    const input = event.target;

    if (!input.name) return;

    const name = input.name.replace(
        /^items-\d+-/,
        ''
    );

    if (!sheetSourceFields.has(name)) return;

    const row = input.closest('[data-item]');

    if (!row) return;
    cancelAutomaticProcess(row);

row.dataset.sheetPending = '1';

sheetRequests.get(row)?.abort();
sheetRequests.delete(row);
    clearTimeout(sheetTimers.get(row));
    sheetRequests.get(row)?.abort();

    row.querySelector('[data-sheet-status]').textContent = (
        'Oczekiwanie na przeliczenie…'
    );

    sheetTimers.set(
        row,
        setTimeout(() => calculateSheet(row), 300)
    );
}

rows.addEventListener(
    'input',
    scheduleSheetCalculation
);

rows.addEventListener(
    'change',
    scheduleSheetCalculation
);
function updateSheetPrice(row) {
    const output = row.querySelector('[data-sheet-price]');

    const widthValue = field(row, 'sheet_width').value;
    const lengthValue = field(row, 'sheet_length').value;
    const priceValue = field(row, 'material_price').value;

    const width = Number(widthValue);
    const length = Number(lengthValue);
    const pricePer1000 = Number(priceValue);

    if (
        widthValue === ''
        || lengthValue === ''
        || priceValue === ''
        || !Number.isInteger(width)
        || !Number.isInteger(length)
        || width <= 0
        || length <= 0
        || !Number.isFinite(pricePer1000)
        || pricePer1000 < 0
    ) {
        output.value = '';
        return;
    }

    const sheetPrice = (
        width * length * pricePer1000 / 1_000_000_000
    );

    output.value = sheetPrice.toFixed(4);
}

function handleSheetPriceChange(event) {
    const name = event.target.name?.replace(
        /^items-\d+-/,
        ''
    );

    if (
        ![
            'sheet_width',
            'sheet_length',
            'material_price',
        ].includes(name)
    ) {
        return;
    }

    const row = event.target.closest('[data-item]');

    if (row) {
        updateSheetPrice(row);
    }
}

rows.addEventListener('input', handleSheetPriceChange);
rows.addEventListener('change', handleSheetPriceChange);

const printModal = document.getElementById('printModal');
const printRows = document.getElementById('printRows');
const printEditor = document.getElementById('printEditor');
const printStatus = document.getElementById('printStatus');

let activePrintRow = null;

function getPrintColors(row) {
    try {
        const value = JSON.parse(
            field(row, 'print_colors').value || '[]'
        );

        return Array.isArray(value) ? value : [];
    } catch {
        return [];
    }
}

function updatePrintBadge(row) {
    const colors = getPrintColors(row);
    const button = row.querySelector('[data-print]');

    button.querySelector('[data-print-count]').textContent = (
        String(colors.length)
    );

    button.classList.toggle(
        'is-active',
        colors.length > 0
    );

    button.title = colors.length
        ? colors.map(color => color.color_name).join(', ')
        : 'Brak nadruku — kliknij, aby dodać kolory';

    button.setAttribute(
        'aria-label',
        `Nadruk. Liczba kolorów: ${colors.length}. Otwórz ustawienia.`
    );
}

function addPrintColor(entry = {}) {
    const row = document.createElement('tr');

    const nameInput = document.createElement('input');

    nameInput.type = 'text';
    nameInput.required = true;
    nameInput.maxLength = 100;
    nameInput.placeholder = 'Nazwa lub kod koloru';
    nameInput.value = entry.color_name ?? '';
    nameInput.dataset.colorName = '';

    nameInput.setAttribute(
        'aria-label',
        'Kolor lub kod koloru'
    );

    const consumptionInput = document.createElement('input');

    consumptionInput.type = 'number';
    consumptionInput.required = true;
    consumptionInput.min = '0';
    consumptionInput.max = '99999999.9999';
    consumptionInput.step = '0.0001';
    consumptionInput.value = (
        entry.consumption_per_1000 ?? '0'
    );

    consumptionInput.dataset.colorConsumption = '';

    consumptionInput.setAttribute(
        'aria-label',
        'Zużycie na 1000 sztuk'
    );

    const remove = document.createElement('button');

    remove.type = 'button';
    remove.className = 'qt-remove';
    remove.textContent = '×';
    remove.setAttribute('aria-label', 'Usuń kolor');

    remove.addEventListener('click', () => {
        row.remove();
    });

    for (
        const control of [
            nameInput,
            consumptionInput,
            remove,
        ]
    ) {
        row.insertCell().append(control);
    }

    printRows.append(row);
}

document.getElementById('addPrintColor')
    .addEventListener('click', () => {
        addPrintColor();

        printRows.lastElementChild
            .querySelector('[data-color-name]')
            .focus();
    });

printModal.querySelectorAll('[data-close]')
    .forEach(button => {
        button.addEventListener('click', () => {
            printModal.close();
        });
    });

rows.addEventListener('click', event => {
    const button = event.target.closest('[data-print]');

    if (!button) return;

    activePrintRow = button.closest('[data-item]');

    printRows.replaceChildren();
    printStatus.textContent = '';

    getPrintColors(activePrintRow).forEach(addPrintColor);

    printModal.showModal();
});

printEditor.addEventListener('submit', event => {
    event.preventDefault();

    if (!printEditor.reportValidity()) return;

    const colors = [...printRows.rows].map(row => ({
        color_name: row.querySelector(
            '[data-color-name]'
        ).value.trim(),

        consumption_per_1000: row.querySelector(
            '[data-color-consumption]'
        ).value,
    }));

    if (colors.length > 100) {
        printStatus.textContent = (
            'Maksymalnie 100 kolorów w jednej pozycji.'
        );
        return;
    }

    if (colors.some(color => !color.color_name)) {
        printStatus.textContent = (
            'Uzupełnij nazwę każdego koloru.'
        );
        return;
    }

    field(activePrintRow, 'print_colors').value = (
        JSON.stringify(colors)
    );
    scheduleFinalPrice(activePrintRow);

    updatePrintBadge(activePrintRow);
    markDirty();
    calculateProcess(activePrintRow);
    printModal.close();
});
const processTimers = new WeakMap();
const processRequests = new WeakMap();

function processFlag(row, name) {
    return (
        String(field(row, name).value).toLowerCase()
        === 'true'
    );
}

function processStatus(row, message) {
    row.querySelector('[data-process-status]').textContent = (
        message
    );
}

function cancelAutomaticProcess(row) {
    clearTimeout(processTimers.get(row));

    processRequests.get(row)?.abort();
    processRequests.delete(row);

    row.dataset.processPending = '0';
    row.dataset.processOk = '0';

    row.querySelector('[data-work]').disabled = false;
}

function lockManualProcess(row) {
    field(row, 'process_manual').value = 'True';

    cancelAutomaticProcess(row);

    processStatus(
        row,
        'Stanowiska ustawione ręcznie. Auto przywraca automat.'
    );

    markDirty();
}

async function calculateProcess(row) {
    cancelAutomaticProcess(row);

    if (!row.isConnected) return;

    if (processFlag(row, 'process_manual')) {
        processStatus(
            row,
            'Stanowiska ustawione ręcznie. Auto przywraca automat.'
        );
        return;
    }

    if (row.dataset.sheetPending === '1') {
        processStatus(
            row,
            'Oczekiwanie na przeliczenie arkusza…'
        );
        return;
    }

    const names = [
        'packaging_type',
        'material',
        'length',
        'width',
        'height',
        'quantity',
        'products_per_sheet',
        'sheet_width',
        'sheet_length',
        'sheet_die_margin',
    ];

    const values = Object.fromEntries(
        names.map(name => [
            name,
            field(row, name).value,
        ])
    );

    const incomplete = names.some(name => (
        name !== 'sheet_die_margin'
        && (
            !values[name]
            || Number(values[name]) <= 0
        )
    ));

    if (incomplete) {
        processStatus(
            row,
            'Uzupełnij dane pozycji i arkusza.'
        );
        return;
    }

    const controller = new AbortController();

    processRequests.set(row, controller);

    row.dataset.processPending = '1';
    row.querySelector('[data-work]').disabled = true;

    processStatus(row, 'Dobieranie procesu…');

    try {
        const url = new URL(
            root.dataset.processUrl,
            location.origin
        );

        Object.entries(values).forEach(([name, value]) => {
            url.searchParams.set(name, value);
        });

        url.searchParams.set(
            'colors_count',
            String(getPrintColors(row).length)
        );

        const response = await fetch(url, {
            signal: controller.signal,
            headers: {
                'Accept': 'application/json',
            },
        });

        if (!response.ok || response.redirected) {
            throw new Error('request');
        }

        const data = await response.json();

        if (
            !row.isConnected
            || processRequests.get(row) !== controller
            || controller.signal.aborted
            || processFlag(row, 'process_manual')
        ) {
            return;
        }

        if (!data.ok) {
            processStatus(row, data.message);
            return;
        }

        let changed = (
            JSON.stringify(workValue(row))
            !== JSON.stringify(data.work_entries)
        );

        field(row, 'work_entries').value = (
            JSON.stringify(data.work_entries)
        );

        for (
            const name of [
                'sheet_width',
                'sheet_length',
                'products_per_sheet',
            ]
        ) {
            changed ||= (
                Number(field(row, name).value)
                !== Number(data[name])
            );

            field(row, name).value = data[name];
        }

        changed ||= (
            processFlag(row, 'sheet_die_margin')
            !== data.sheet_die_margin
        );

        field(row, 'sheet_die_margin').value = (
            data.sheet_die_margin ? 'True' : 'False'
        );

        if (!processFlag(row, 'hours_manual')) {
            changed ||= (
                Number(field(row, 'hours').value)
                !== Number(data.hours)
            );

            field(row, 'hours').value = data.hours;
        }

        row.dataset.processOk = '1';

        processStatus(row, data.message);

        refreshRows();
        updateSheetPrice(row);

        if (changed) {
            markDirty();
        }

    } catch (error) {
        if (
            error.name !== 'AbortError'
            && processRequests.get(row) === controller
        ) {
            processStatus(
                row,
                'Nie udało się przeliczyć procesu. Spróbuj ponownie.'
            );
        }

    } finally {
        if (processRequests.get(row) === controller) {
            row.dataset.processPending = '0';
            row.querySelector('[data-work]').disabled = false;
        }
    }
}

rows.addEventListener('input', event => {
    const name = event.target.name?.replace(
        /^items-\d+-/,
        ''
    );

    if (
        ![
            'quantity',
            'sheet_width',
            'sheet_length',
        ].includes(name)
    ) {
        return;
    }

    const row = event.target.closest('[data-item]');

    cancelAutomaticProcess(row);

    processTimers.set(
        row,
        setTimeout(() => calculateProcess(row), 300)
    );
});

rows.addEventListener('click', event => {
    const button = event.target.closest('[data-auto-process]');

    if (!button) return;

    const row = button.closest('[data-item]');

    field(row, 'process_manual').value = 'False';

    markDirty();
    calculateProcess(row);
});

tableForm.addEventListener('submit', event => {
    const blocked = [
        ...rows.querySelectorAll('[data-item]')
    ].some(row => (
        row.dataset.sheetPending === '1'
        || (
            !processFlag(row, 'process_manual')
            && (
                row.dataset.processPending === '1'
                || row.dataset.processOk !== '1'
            )
        )
    ));

    if (blocked) {
        event.preventDefault();
        markDirty();

        document.getElementById('saveStatus').textContent = (
            'Poczekaj na obliczenia lub popraw błąd procesu. '
            + 'Możesz też ustawić stanowiska ręcznie.'
        );
    }
});

rows.querySelectorAll('[data-item]').forEach(row => {
    calculateProcess(row);
});
const priceTimers = new WeakMap();
const priceRequests = new WeakMap();
const lastPrices = new WeakMap();

function scheduleFinalPrice(row) {
    if (!lastPrices.has(row)) {
        lastPrices.set(row, field(row, 'price').value);
    }

    clearTimeout(priceTimers.get(row));

    priceRequests.get(row)?.abort();
    priceRequests.delete(row);

    field(row, 'price').value = '';

    priceTimers.set(
        row,
        setTimeout(() => calculateFinalPrice(row), 200)
    );
}

async function calculateFinalPrice(row) {
    if (!row.isConnected) return;

    const status = row.querySelector('[data-price-status]');
    const output = field(row, 'price');

    if (
        row.dataset.sheetPending === '1'
        || row.dataset.processPending === '1'
        || (
            !processFlag(row, 'process_manual')
            && row.dataset.processOk !== '1'
        )
    ) {
        status.textContent = (
            'Oczekiwanie na arkusz i proces…'
        );
        return;
    }

    const rate = (
        tableForm.querySelector(
            '[name="labor_hour_cost"]'
        )?.value ?? ''
    );

    const values = {
        quantity: field(row, 'quantity').value,
        products_per_sheet: field(row, 'products_per_sheet').value,
        sheet_width: field(row, 'sheet_width').value,
        sheet_length: field(row, 'sheet_length').value,
        material_price: field(row, 'material_price').value,
        labor_hours: field(row, 'hours').value,
        labor_hour_cost: rate,
        print_colors: field(row, 'print_colors').value,
    };

    const incomplete = Object.entries(values).some(
        ([name, value]) => (
            name !== 'print_colors'
            && (
                value === ''
                || !Number.isFinite(Number(value))
            )
        )
    );

    if (incomplete) {
        status.textContent = (
            'Uzupełnij dane i koszt roboczogodziny.'
        );
        return;
    }

    const controller = new AbortController();

    priceRequests.set(row, controller);
    status.textContent = 'Obliczanie ceny…';

    try {
        const response = await fetch(root.dataset.priceUrl, {
            method: 'POST',
            signal: controller.signal,
            headers: {
                'Accept': 'application/json',
                'X-CSRFToken': tableForm.querySelector(
                    '[name="csrfmiddlewaretoken"]'
                ).value,
            },
            body: new URLSearchParams(values),
        });

        if (!response.ok || response.redirected) {
            throw new Error('request');
        }

        const data = await response.json();

        if (
            !row.isConnected
            || priceRequests.get(row) !== controller
            || controller.signal.aborted
        ) {
            return;
        }

        if (!data.ok) {
            status.textContent = data.message;
            return;
        }

        output.value = data.unit_price;

        output.title = (
            `Cały nakład — materiał: ${data.material_total} PLN; `
            + `praca: ${data.labor_total} PLN; `
            + `farba: ${data.ink_total} PLN (${data.ink_kg} kg).`
        );

        const sheetOutput = row.querySelector(
            '[data-sheet-price]'
        );

        if (sheetOutput) {
            sheetOutput.value = data.sheet_price;
        }

        status.textContent = '';

        if (
            Number(lastPrices.get(row))
            !== Number(data.unit_price)
        ) {
            markDirty();
        }

        lastPrices.set(row, data.unit_price);

    } catch (error) {
        if (
            error.name !== 'AbortError'
            && priceRequests.get(row) === controller
        ) {
            status.textContent = (
                'Nie udało się obliczyć ceny.'
            );
        }
    }
}

const priceSourceFields = new Set([
    'quantity',
    'products_per_sheet',
    'sheet_width',
    'sheet_length',
    'material_price',
    'hours',
    'length',
    'width',
    'height',
    'packaging_type',
    'material',
]);

function handleFinalPriceInput(event) {
    if (event.target.name === 'labor_hour_cost') {
        rows.querySelectorAll('[data-item]').forEach(row => {
            scheduleFinalPrice(row);
        });

        return;
    }

    const name = event.target.name?.replace(
        /^items-\d+-/,
        ''
    );

    if (!priceSourceFields.has(name)) return;

    const row = event.target.closest('[data-item]');

    if (row) {
        scheduleFinalPrice(row);
    }
}

tableForm.addEventListener('input', handleFinalPriceInput);
tableForm.addEventListener('change', handleFinalPriceInput);
    refreshRows();
})();
