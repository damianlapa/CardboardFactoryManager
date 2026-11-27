(() => {
    'use strict';

    const root = document.getElementById('quotationEditor');
    if (!root) return;

    const byId = id => document.getElementById(id);
    const rows = byId('itemRows');
    const tableForm = byId('quotationItems');
    const total = byId('id_items-TOTAL_FORMS');
    const initial = Number(byId('id_items-INITIAL_FORMS').value);
    const stations = JSON.parse(byId('workstationsData').textContent);

    const field = (row, name) => (
        row.querySelector(`[name$="-${name}"]`)
    );

    const items = () => [
    ...rows.querySelectorAll(
        '[data-item]:not([data-deleted])'
    ),
];

    const flag = (row, name) => (
        String(field(row, name)?.value).toLowerCase() === 'true'
    );

    const setFlag = (row, name, value) => {
        const input = field(row, name);

        if (input) {
            input.value = value ? 'True' : 'False';
        }
    };

    const jsonList = (row, name) => {
        try {
            const value = JSON.parse(
                field(row, name).value || '[]'
            );

            return Array.isArray(value) ? value : [];
        } catch {
            return [];
        }
    };

    const workValue = row => jsonList(row, 'work_entries');
    const getPrintColors = row => jsonList(row, 'print_colors');

    const inputName = input => (
        input.name?.replace(/^items-\d+-/, '')
    );

    const say = (row, selector, message) => {
        const output = row.querySelector(selector);

        if (output) {
            output.textContent = message;
        }
    };

    let dirty = false;

    function markDirty() {
        dirty = true;
        byId('saveStatus').textContent = (
            'Masz niezapisane zmiany.'
        );
    }

    const sheetTimers = new WeakMap();
    const sheetRequests = new WeakMap();

    const processTimers = new WeakMap();
    const processRequests = new WeakMap();

    const priceTimers = new WeakMap();
    const priceRequests = new WeakMap();
    const lastPrices = new WeakMap();

    const sheetSourceFields = new Set([
        'packaging_type',
        'width',
        'length',
        'height',
        'material',
        'products_per_sheet',
    ]);

    const priceSourceFields = new Set([
        ...sheetSourceFields,
        'quantity',
        'sheet_width',
        'sheet_length',
        'material_price',
        'hours',
    ]);

    function abortRequest(requests, row) {
        requests.get(row)?.abort();
        requests.delete(row);
    }

    function isCurrent(requests, row, controller) {
        return (
            row.isConnected
            && requests.get(row) === controller
            && !controller.signal.aborted
        );
    }

    async function fetchJSON(url, options) {
        const response = await fetch(url, options);

        if (!response.ok || response.redirected) {
            throw new Error('request');
        }

        return response.json();
    }

    // FEFCO

    function compactFefco(select) {
        const option = select.selectedOptions[0];

        if (!option?.value) return;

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
                if (
                    !option.value
                    || option.dataset.fullLabel
                ) {
                    return;
                }

                option.dataset.fullLabel = (
                    option.textContent.trim()
                );

                const match = option.dataset.fullLabel.match(
                    /(?:FEFCO\s*)?(\d{3,4})/i
                );

                option.dataset.shortCode = match
                    ? String(Number(match[1]))
                    : option.dataset.fullLabel;
            });

            compactFefco(select);
        });
    }

    // Prezentacja pozycji

    function updateHoursState(row) {
        const manual = flag(row, 'hours_manual');
        const note = row.querySelector('[data-hours-note]');

        if (note) {
            note.hidden = !manual;
        }

        row.querySelector('.qt-hours-control')
            ?.classList.toggle('is-manual', manual);
    }

    function updateMaterialPriceMode(row) {
        const manual = flag(row, 'material_price_manual');

        say(
            row,
            '[data-material-price-mode]',
            manual ? 'Cena ręczna' : 'Auto'
        );

        row.querySelector('.qt-material-price-control')
            ?.classList.toggle('is-manual', manual);
    }

    function updatePrintBadge(row) {
        const colors = getPrintColors(row);
        const button = row.querySelector('[data-print]');

        if (!button) return;

        button.querySelector(
            '[data-print-count]'
        ).textContent = String(colors.length);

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

    function updateSheetPrice(row) {
        const output = row.querySelector(
            '[data-sheet-price]'
        );

        if (!output) return;

        const values = [
            'sheet_width',
            'sheet_length',
            'material_price',
        ].map(name => field(row, name).value);

        const [width, length, price] = values.map(Number);

        const invalid = (
            values.some(value => value === '')
            || !Number.isInteger(width)
            || width <= 0
            || !Number.isInteger(length)
            || length <= 0
            || !Number.isFinite(price)
            || price < 0
        );

        output.value = invalid
            ? ''
            : (
                width * length * price / 1_000_000_000
            ).toFixed(4);
    }

    function refreshRows() {
        const list = items();

        list.forEach((row, index) => {
            row.querySelector(
                '[data-number]'
            ).textContent = String(index + 1);

            row.querySelector('[data-work]').title = (
                `Kalkulator godzin · wpisów: ${workValue(row).length}`
            );
            updateItemState(row);
            updateHoursState(row);
            updatePrintBadge(row);
            updateMaterialPriceMode(row);
            updateSheetPrice(row);
            scheduleFinalPrice(row);
        });

        byId('emptyItems').hidden = list.length > 0;

        prepareFefco();
    }

    // Dodawanie i usuwanie niezapisanych pozycji

    function syncItemForms() {
    let nextIndex = initial;

    rows.querySelectorAll('[data-item]').forEach(row => {
        const match = field(row, 'id').name.match(
            /^items-(\d+)-id$/
        );

        // Indeksy zapisanych pozycji pozostają bez zmian.
        if (!match || Number(match[1]) < initial) return;

        row.querySelectorAll(
            '[name], [id], [for], [aria-describedby]'
        ).forEach(element => {
            [
                'name',
                'id',
                'for',
                'aria-describedby',
            ].forEach(attribute => {
                if (!element.hasAttribute(attribute)) return;

                element.setAttribute(
                    attribute,
                    element.getAttribute(attribute).replace(
                        /items-\d+-/g,
                        `items-${nextIndex}-`
                    )
                );
            });
        });

        nextIndex += 1;
    });

    total.value = String(nextIndex);

    items().forEach((row, index) => {
        field(row, 'ORDER').value = String(index + 1);
    });
}

function newItemRow() {
    const fragment = byId('emptyItem')
        .content.cloneNode(true);

    const index = Number(total.value);

    fragment.querySelectorAll('*').forEach(element => {
        [
            'id',
            'name',
            'for',
            'aria-describedby',
        ].forEach(attribute => {
            if (!element.hasAttribute(attribute)) return;

            element.setAttribute(
                attribute,
                element.getAttribute(attribute).replaceAll(
                    '__prefix__',
                    String(index)
                )
            );
        });
    });

    const row = fragment.querySelector('[data-item]');

    field(row, 'id').value = '';
    setFlag(row, 'DELETE', false);

    return row;
}

byId('addItem').addEventListener('click', () => {
    const row = newItemRow();

    rows.append(row);

    syncItemForms();
    refreshRows();
    markDirty();

    row.querySelector('select')?.focus();
});

function duplicateItem(source) {
    const row = newItemRow();

    source.querySelectorAll('[name]').forEach(input => {
        const name = inputName(input);

        if (
            [
                'id',
                'quotation',
                'ORDER',
                'DELETE',
            ].includes(name)
        ) {
            return;
        }

        const target = field(row, name);

        if (!target) return;

        if (
            ['checkbox', 'radio'].includes(input.type)
        ) {
            target.checked = input.checked;
        } else {
            target.value = input.value;
        }
    });

    const sourceMaterial = source.querySelector(
        '[data-material]'
    );

    const material = row.querySelector(
        '[data-material]'
    );

    material.textContent = sourceMaterial.textContent;
    material.title = sourceMaterial.title;

    let anchor = source;

    if (
        source.nextElementSibling
            ?.classList.contains('qt-row-errors')
    ) {
        anchor = source.nextElementSibling;
    }
    field(row, 'decision').value = 'PENDING';
    anchor.after(row);

    syncItemForms();
    refreshRows();
    markDirty();

    if (source.dataset.sheetPending === '1') {
        calculateSheet(row);
    } else {
        calculateProcess(row);
    }

    row.querySelector('select')?.focus();
}

function hideDeletedItem(row) {
    row.dataset.deleted = 'true';
    row.hidden = true;

    // Wyłączamy walidację pól ukrytej pozycji.
    // ID i DELETE muszą nadal zostać wysłane do Django.
    row.querySelectorAll('[name]').forEach(input => {
        if (
            ![
                'id',
                'quotation',
                'ORDER',
                'DELETE',
            ].includes(inputName(input))
        ) {
            input.disabled = true;
        }
    });

    const error = row.nextElementSibling;

    if (error?.classList.contains('qt-row-errors')) {
        error.hidden = true;
    }
}

function removeItem(row) {
    clearTimeout(sheetTimers.get(row));
    clearTimeout(priceTimers.get(row));

    abortRequest(sheetRequests, row);
    abortRequest(priceRequests, row);

    cancelAutomaticProcess(row);

    const match = field(row, 'id').name.match(
        /^items-(\d+)-id$/
    );

    const persisted = (
        match && Number(match[1]) < initial
    );

    if (persisted) {
        setFlag(row, 'DELETE', true);
        hideDeletedItem(row);
    } else {
        const error = row.nextElementSibling;

        if (error?.classList.contains('qt-row-errors')) {
            error.remove();
        }

        row.remove();
    }

    syncItemForms();
    refreshRows();
    markDirty();
}

function closeItemMenus(except = null) {
    rows.querySelectorAll(
        '.qt-item-menu[open]'
    ).forEach(menu => {
        if (menu !== except) {
            menu.open = false;
        }
    });
}

document.addEventListener('click', event => {
    closeItemMenus(
        event.target.closest('.qt-item-menu')
    );
});

document.addEventListener('keydown', event => {
    if (event.key === 'Escape') {
        closeItemMenus();
    }
});

    function removeDraft(row) {
        if (items().indexOf(row) < initial) return;

        clearTimeout(sheetTimers.get(row));
        clearTimeout(priceTimers.get(row));

        abortRequest(sheetRequests, row);
        abortRequest(priceRequests, row);
        cancelAutomaticProcess(row);

        const error = row.nextElementSibling;

        if (error?.classList.contains('qt-row-errors')) {
            error.remove();
        }

        row.remove();

        items().forEach((current, index) => {
            if (index < initial) return;

            current.querySelectorAll(
                '[name], [id], [for], [aria-describedby]'
            ).forEach(element => {
                [
                    'name',
                    'id',
                    'for',
                    'aria-describedby',
                ].forEach(attribute => {
                    if (!element.hasAttribute(attribute)) return;

                    element.setAttribute(
                        attribute,
                        element.getAttribute(attribute).replace(
                            /items-\d+-/g,
                            `items-${index}-`
                        )
                    );
                });
            });
        });

        total.value = String(items().length);

        refreshRows();
        markDirty();
    }

    rows.addEventListener('focusin', event => {
        if (
            !event.target.matches(
                'select[name$="-packaging_type"]'
            )
        ) {
            return;
        }

        [...event.target.options].forEach(option => {
            if (option.dataset.fullLabel) {
                option.textContent = option.dataset.fullLabel;
            }
        });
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

    // Modale

    const materialModal = byId('materialModal');
    const workModal = byId('workModal');
    const printModal = byId('printModal');

    [
        materialModal,
        workModal,
        printModal,
    ].forEach(modal => {
        modal.querySelectorAll('[data-close]')
            .forEach(button => {
                button.addEventListener(
                    'click',
                    () => modal.close()
                );
            });
    });

    let activeMaterialRow = null;
    let activeWorkRow = null;
    let activePrintRow = null;

    // Wybór materiału

    let selectedFlute = (
        materialModal.querySelector(
            '[data-flute].is-active'
        )?.dataset.flute || ''
    );

    let page = 1;
    let pages = 1;
    let materialController = null;
    let materialDebounce;

    function queueMaterials() {
        clearTimeout(materialDebounce);
        materialController?.abort();

        materialDebounce = setTimeout(
            () => loadMaterials(),
            250
        );
    }

    async function loadMaterials(nextPage = 1) {
        if (!activeMaterialRow?.isConnected) return;

        clearTimeout(materialDebounce);
        materialController?.abort();

        const controller = new AbortController();
        materialController = controller;

        const selectedRow = activeMaterialRow;
        const status = byId('materialStatus');
        const results = byId('materialResults');

        results.replaceChildren();
        status.textContent = 'Wczytywanie materiałów…';

        byId('materialPrevious').disabled = true;
        byId('materialNext').disabled = true;

        const url = new URL(
            root.dataset.materialsUrl,
            location.origin
        );

        const params = {
            search: byId('materialQuery').value,
            page: String(nextPage),
            flute: selectedFlute,
            gsm: byId('materialGsm').value,
        };

        [
            'quantity',
            'products_per_sheet',
            'sheet_width',
            'sheet_length',
        ].forEach(name => {
            params[name] = field(selectedRow, name).value;
        });

        Object.entries(params).forEach(([name, value]) => {
            url.searchParams.set(name, value);
        });

        try {
            const data = await fetchJSON(url, {
                signal: controller.signal,
                headers: {
                    Accept: 'application/json',
                },
            });

            if (
                materialController !== controller
                || controller.signal.aborted
                || activeMaterialRow !== selectedRow
                || !selectedRow.isConnected
                || !materialModal.open
            ) {
                return;
            }

            page = data.page;
            pages = data.pages;

            const hasArea = (
                data.area_m2 !== null
                && data.area_m2 !== undefined
            );

            for (const item of data.rows || []) {
                const button = document.createElement('button');

                button.type = 'button';
                button.className = 'qt-material-choice';

                const title = document.createElement('strong');
                title.textContent = item.label;

                const meta = document.createElement('span');

                const priceDescription = (
                    item.price_per_1000_m2 == null
                        ? (
                            hasArea
                                ? `Brak progu cenowego dla ${data.area_m2} m².`
                                : 'Cena zostanie dobrana po wyliczeniu arkusza.'
                        )
                        : (
                            `${item.price_per_1000_m2} PLN/1000 m²`
                            + ` · Próg: ${item.price_range}`
                        )
                );

                meta.textContent = (
                    `${priceDescription} · `
                    + `Cennik: ${item.date_start} – `
                    + `${item.date_end || 'bez daty końcowej'}`
                );

                button.append(title, meta);

                button.addEventListener('click', () => {
                    if (
                        !selectedRow.isConnected
                        || activeMaterialRow !== selectedRow
                    ) {
                        return;
                    }

                    field(selectedRow, 'material').value = item.id;

                    const materialButton = selectedRow.querySelector(
                        '[data-material]'
                    );

                    materialButton.textContent = item.index;
                    materialButton.title = item.label;

                    setFlag(
                        selectedRow,
                        'material_price_manual',
                        false
                    );

                    const priceInput = field(
                        selectedRow,
                        'material_price'
                    );

                    priceInput.value = (
                        item.price_per_1000_m2 ?? ''
                    );

                    priceInput.title = '';

                    updateMaterialPriceMode(selectedRow);
                    updateSheetPrice(selectedRow);

                    calculateSheet(selectedRow);
                    scheduleFinalPrice(selectedRow);

                    markDirty();
                    materialModal.close();
                });

                results.append(button);
            }

            status.textContent = data.error || (
                data.count
                    ? (
                        `Znaleziono: ${data.count}`
                        + (
                            hasArea
                                ? ` · ${data.area_m2} m² · Od najniższej ceny`
                                : ''
                        )
                    )
                    : 'Brak pasujących materiałów.'
            );

            byId('materialPage').textContent = (
                `${page} / ${pages}`
            );

            byId('materialPrevious').disabled = page <= 1;
            byId('materialNext').disabled = page >= pages;

        } catch (error) {
            if (
                error.name !== 'AbortError'
                && materialController === controller
            ) {
                status.textContent = (
                    'Nie udało się pobrać materiałów. '
                    + 'Spróbuj ponownie.'
                );
            }
        }
    }

    materialModal.addEventListener('close', () => {
        clearTimeout(materialDebounce);
        materialController?.abort();
        activeMaterialRow = null;
    });

    materialModal.querySelectorAll('[data-flute]')
        .forEach(button => {
            button.addEventListener('click', () => {
                selectedFlute = button.dataset.flute;

                materialModal.querySelectorAll('[data-flute]')
                    .forEach(item => {
                        const active = item === button;

                        item.classList.toggle(
                            'is-active',
                            active
                        );

                        item.setAttribute(
                            'aria-pressed',
                            String(active)
                        );
                    });

                loadMaterials();
            });
        });

    byId('materialGsm').addEventListener(
        'input',
        queueMaterials
    );

    byId('materialQuery').addEventListener(
        'input',
        queueMaterials
    );

    byId('materialSearch').addEventListener('submit', event => {
        event.preventDefault();
        loadMaterials();
    });

    byId('materialPrevious').addEventListener(
        'click',
        () => loadMaterials(page - 1)
    );

    byId('materialNext').addEventListener(
        'click',
        () => loadMaterials(page + 1)
    );

    // Kalkulator roboczogodzin

    const workRows = byId('workRows');

    function addWork(entry = {}) {
        const row = document.createElement('tr');

        const select = document.createElement('select');
        select.required = true;

        select.setAttribute('aria-label', 'Stanowisko');

        select.add(
            new Option('— Wybierz stanowisko —', '')
        );

        stations.forEach(station => {
            select.add(
                new Option(station.name, String(station.id))
            );
        });

        select.value = entry.work_station
            ? String(entry.work_station)
            : '';

        const employees = document.createElement('input');

        Object.assign(employees, {
            type: 'number',
            min: '1',
            step: '1',
            required: true,
            value: entry.employees ?? 1,
        });

        employees.setAttribute(
            'aria-label',
            'Liczba pracowników'
        );

        const hours = document.createElement('input');

        Object.assign(hours, {
            type: 'number',
            min: '0',
            max: '99999999.99',
            step: '0.01',
            required: true,
            value: entry.hours ?? '0.00',
        });

        hours.setAttribute(
            'aria-label',
            'Liczba godzin'
        );

        const remove = document.createElement('button');

        Object.assign(remove, {
            type: 'button',
            className: 'qt-remove',
            textContent: '×',
        });

        remove.setAttribute(
            'aria-label',
            'Usuń wpis godzin'
        );

        remove.addEventListener('click', () => row.remove());

        [
            select,
            employees,
            hours,
            remove,
        ].forEach(control => {
            row.insertCell().append(control);
        });

        workRows.append(row);
    }

    byId('addWork').addEventListener(
        'click',
        () => addWork()
    );

    byId('workEditor').addEventListener('submit', event => {
        event.preventDefault();

        if (
            !event.currentTarget.reportValidity()
            || !activeWorkRow?.isConnected
        ) {
            return;
        }

        const entries = [...workRows.rows].map(row => ({
            work_station: Number(
                row.querySelector('select').value
            ),
            employees: Number(
                row.querySelectorAll('input')[0].value
            ),
            hours: row.querySelectorAll('input')[1].value,
        }));

        if (entries.length > 100) {
            byId('workStatus').textContent = (
                'Maksymalnie 100 wpisów w jednej pozycji.'
            );
            return;
        }

        field(activeWorkRow, 'work_entries').value = (
            JSON.stringify(entries)
        );

        // Łączne roboczogodziny: pracownicy × czas.
        const hundredths = entries.reduce(
            (sum, entry) => (
                sum
                + Math.round(Number(entry.hours) * 100)
                * entry.employees
            ),
            0
        );

        field(activeWorkRow, 'hours').value = (
            hundredths / 100
        ).toFixed(2);

        setFlag(activeWorkRow, 'hours_manual', false);

        lockManualProcess(activeWorkRow);
        refreshRows();

        workModal.close();
    });

    // Nadruk

    const printRows = byId('printRows');

    function addPrintColor(entry = {}) {
        const row = document.createElement('tr');

        const name = document.createElement('input');

        Object.assign(name, {
            type: 'text',
            required: true,
            maxLength: 100,
            placeholder: 'Nazwa lub kod koloru',
            value: entry.color_name ?? '',
        });

        name.dataset.colorName = '';

        name.setAttribute(
            'aria-label',
            'Kolor lub kod koloru'
        );

        const consumption = document.createElement('input');

        Object.assign(consumption, {
            type: 'number',
            required: true,
            min: '0',
            max: '99999999.9999',
            step: '0.0001',
            value: entry.consumption_per_1000 ?? '0',
        });

        consumption.dataset.colorConsumption = '';

        consumption.setAttribute(
            'aria-label',
            'Zużycie na 1000 sztuk'
        );

        const remove = document.createElement('button');

        Object.assign(remove, {
            type: 'button',
            className: 'qt-remove',
            textContent: '×',
        });

        remove.setAttribute(
            'aria-label',
            'Usuń kolor'
        );

        remove.addEventListener('click', () => row.remove());

        [
            name,
            consumption,
            remove,
        ].forEach(control => {
            row.insertCell().append(control);
        });

        printRows.append(row);
    }

    byId('addPrintColor').addEventListener('click', () => {
        addPrintColor();

        printRows.lastElementChild
            .querySelector('[data-color-name]')
            .focus();
    });

    byId('printEditor').addEventListener('submit', event => {
        event.preventDefault();

        if (
            !event.currentTarget.reportValidity()
            || !activePrintRow?.isConnected
        ) {
            return;
        }

        const colors = [...printRows.rows].map(row => ({
            color_name: row.querySelector(
                '[data-color-name]'
            ).value.trim(),

            consumption_per_1000: row.querySelector(
                '[data-color-consumption]'
            ).value,
        }));

        if (
            colors.length > 100
            || colors.some(color => !color.color_name)
        ) {
            byId('printStatus').textContent = (
                colors.length > 100
                    ? 'Maksymalnie 100 kolorów w jednej pozycji.'
                    : 'Uzupełnij nazwę każdego koloru.'
            );

            return;
        }

        field(activePrintRow, 'print_colors').value = (
            JSON.stringify(colors)
        );

        updatePrintBadge(activePrintRow);
        markDirty();

        calculateProcess(activePrintRow);
        scheduleFinalPrice(activePrintRow);

        printModal.close();
    });

    // Obliczanie arkusza i procesu

    function cancelAutomaticProcess(row) {
        clearTimeout(processTimers.get(row));
        abortRequest(processRequests, row);

        row.dataset.processPending = '0';
        row.dataset.processOk = '0';

        row.querySelector('[data-work]').disabled = false;
    }

    function lockManualProcess(row) {
        setFlag(row, 'process_manual', true);

        cancelAutomaticProcess(row);

        say(
            row,
            '[data-process-status]',
            'Stanowiska ustawione ręcznie. Auto przywraca automat.'
        );

        markDirty();
    }

    async function calculateSheet(row) {
        clearTimeout(sheetTimers.get(row));
        abortRequest(sheetRequests, row);
        cancelAutomaticProcess(row);

        if (!row.isConnected) return;

        row.dataset.sheetPending = '1';
        scheduleFinalPrice(row);

        const values = Object.fromEntries(
            [...sheetSourceFields].map(name => [
                name,
                field(row, name).value,
            ])
        );

        const complete = Object.entries(values).every(
            ([name, value]) => (
                value !== ''
                && Number.isFinite(Number(value))
                && Number(value) > 0
                && (
                    name === 'products_per_sheet'
                    || Number.isInteger(Number(value))
                )
            )
        );

        if (!complete) {
            row.dataset.sheetPending = '0';

            say(
                row,
                '[data-sheet-status]',
                'Uzupełnij FEFCO, materiał i wymiary pudełka.'
            );

            return;
        }

        const controller = new AbortController();
        sheetRequests.set(row, controller);

        say(
            row,
            '[data-sheet-status]',
            'Obliczanie arkusza…'
        );

        try {
            const url = new URL(
                root.dataset.sheetUrl,
                location.origin
            );

            Object.entries(values).forEach(([name, value]) => {
                url.searchParams.set(name, value);
            });

            const data = await fetchJSON(url, {
                signal: controller.signal,
                headers: {
                    Accept: 'application/json',
                },
            });

            if (!isCurrent(sheetRequests, row, controller)) {
                return;
            }

            say(
                row,
                '[data-sheet-status]',
                data.message || ''
            );

            if (!data.ok) return;

            [
                'sheet_width',
                'sheet_length',
                'products_per_sheet',
            ].forEach(name => {
                field(row, name).value = data[name];
            });

            setFlag(row, 'sheet_die_margin', false);
            row.dataset.sheetPending = '0';

            updateSheetPrice(row);
            calculateProcess(row);
            markDirty();

        } catch (error) {
            if (
                error.name !== 'AbortError'
                && isCurrent(sheetRequests, row, controller)
            ) {
                say(
                    row,
                    '[data-sheet-status]',
                    'Nie udało się obliczyć arkusza. Spróbuj ponownie.'
                );
            }

        } finally {
            if (sheetRequests.get(row) === controller) {
                sheetRequests.delete(row);
                row.dataset.sheetPending = '0';

                scheduleFinalPrice(row);
            }
        }
    }

    function queueSheet(row) {
        cancelAutomaticProcess(row);

        clearTimeout(sheetTimers.get(row));
        abortRequest(sheetRequests, row);

        row.dataset.sheetPending = '1';

        say(
            row,
            '[data-sheet-status]',
            'Oczekiwanie na przeliczenie…'
        );

        sheetTimers.set(
            row,
            setTimeout(() => calculateSheet(row), 300)
        );
    }

    async function calculateProcess(row) {
        cancelAutomaticProcess(row);

        if (!row.isConnected) return;

        scheduleFinalPrice(row);

        if (flag(row, 'process_manual')) {
            say(
                row,
                '[data-process-status]',
                'Stanowiska ustawione ręcznie. Auto przywraca automat.'
            );

            return;
        }

        if (row.dataset.sheetPending === '1') {
            say(
                row,
                '[data-process-status]',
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
                || !Number.isFinite(Number(values[name]))
                || Number(values[name]) <= 0
            )
        ));

        if (incomplete) {
            say(
                row,
                '[data-process-status]',
                'Uzupełnij dane pozycji i arkusza.'
            );

            return;
        }

        const controller = new AbortController();
        processRequests.set(row, controller);

        row.dataset.processPending = '1';
        row.querySelector('[data-work]').disabled = true;

        say(
            row,
            '[data-process-status]',
            'Dobieranie procesu…'
        );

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

            const data = await fetchJSON(url, {
                signal: controller.signal,
                headers: {
                    Accept: 'application/json',
                },
            });

            if (
                !isCurrent(processRequests, row, controller)
                || flag(row, 'process_manual')
            ) {
                return;
            }

            if (!data.ok) {
                say(
                    row,
                    '[data-process-status]',
                    data.message || 'Nie udało się dobrać procesu.'
                );

                return;
            }

            let changed = (
                JSON.stringify(workValue(row))
                !== JSON.stringify(data.work_entries)
            );

            field(row, 'work_entries').value = (
                JSON.stringify(data.work_entries)
            );

            [
                'sheet_width',
                'sheet_length',
                'products_per_sheet',
            ].forEach(name => {
                changed ||= (
                    Number(field(row, name).value)
                    !== Number(data[name])
                );

                field(row, name).value = data[name];
            });

            changed ||= (
                flag(row, 'sheet_die_margin')
                !== Boolean(data.sheet_die_margin)
            );

            setFlag(
                row,
                'sheet_die_margin',
                Boolean(data.sheet_die_margin)
            );

            if (!flag(row, 'hours_manual')) {
                changed ||= (
                    Number(field(row, 'hours').value)
                    !== Number(data.hours)
                );

                field(row, 'hours').value = data.hours;
            }

            row.dataset.processOk = '1';

            say(
                row,
                '[data-process-status]',
                data.message || ''
            );

            refreshRows();

            if (changed) {
                markDirty();
            }

        } catch (error) {
            if (
                error.name !== 'AbortError'
                && isCurrent(processRequests, row, controller)
            ) {
                say(
                    row,
                    '[data-process-status]',
                    'Nie udało się przeliczyć procesu. Spróbuj ponownie.'
                );
            }

        } finally {
            if (processRequests.get(row) === controller) {
                processRequests.delete(row);

                row.dataset.processPending = '0';
                row.querySelector('[data-work]').disabled = false;

                scheduleFinalPrice(row);
            }
        }
    }

    function queueProcess(row) {
        cancelAutomaticProcess(row);

        processTimers.set(
            row,
            setTimeout(() => calculateProcess(row), 300)
        );
    }

    // Cena materiału i końcowa cena opakowania

    function scheduleFinalPrice(row) {
        if (!row.isConnected) return;

        if (!lastPrices.has(row)) {
            lastPrices.set(
                row,
                field(row, 'price').value
            );
        }

        clearTimeout(priceTimers.get(row));
        abortRequest(priceRequests, row);

        field(row, 'price').value = '';
        field(row, 'price').title = '';

        priceTimers.set(
            row,
            setTimeout(() => calculateFinalPrice(row), 200)
        );
    }

    async function calculateFinalPrice(row) {
        if (!row.isConnected) return;

        if (row.dataset.sheetPending === '1') {
            say(
                row,
                '[data-price-status]',
                'Oczekiwanie na arkusz…'
            );

            return;
        }

        const manual = flag(row, 'material_price_manual');

        const values = {
            material: field(row, 'material').value,

            material_price_manual: manual
                ? 'True'
                : 'False',

            quantity: field(row, 'quantity').value,

            products_per_sheet: field(
                row,
                'products_per_sheet'
            ).value,

            sheet_width: field(row, 'sheet_width').value,
            sheet_length: field(row, 'sheet_length').value,

            material_price: field(
                row,
                'material_price'
            ).value,

            labor_hours: field(row, 'hours').value,

            labor_hour_cost: tableForm.querySelector(
                '[name="labor_hour_cost"]'
            )?.value ?? '',

            print_colors: field(row, 'print_colors').value,

            extra_costs: field(row, 'extra_costs').value || '[]',
        };

        const incomplete = Object.entries(values).some(
            ([name, value]) => (
                ![
                    'print_colors',
                    'material_price_manual',
                    'extra_costs',
                ].includes(name)
                && (
                    name !== 'material_price'
                    || manual
                )
                && (
                    value === ''
                    || !Number.isFinite(Number(value))
                )
            )
        );

        if (incomplete) {
            say(
                row,
                '[data-price-status]',
                'Uzupełnij dane i koszt roboczogodziny.'
            );

            return;
        }

        const controller = new AbortController();
        priceRequests.set(row, controller);

        say(
            row,
            '[data-price-status]',
            'Obliczanie ceny…'
        );

        try {
            const data = await fetchJSON(
                root.dataset.priceUrl,
                {
                    method: 'POST',
                    signal: controller.signal,

                    headers: {
                        Accept: 'application/json',

                        'X-CSRFToken': tableForm.querySelector(
                            '[name="csrfmiddlewaretoken"]'
                        ).value,
                    },

                    body: new URLSearchParams(values),
                }
            );

            if (!isCurrent(priceRequests, row, controller)) {
                return;
            }

            if (!data.ok) {
                if (!flag(row, 'material_price_manual')) {
                    field(row, 'material_price').value = '';
                    field(row, 'material_price').title = '';

                    updateSheetPrice(row);
                }

                say(
                    row,
                    '[data-price-status]',
                    data.message || 'Nie udało się dobrać ceny.'
                );

                return;
            }

            if (!flag(row, 'material_price_manual')) {
                const previous = field(
                    row,
                    'material_price'
                ).value;

                field(row, 'material_price').value = (
                    data.material_price
                );

                if (
                    previous === ''
                    || Number(previous) !== Number(data.material_price)
                ) {
                    markDirty();
                }
            }

            field(row, 'material_price').title = (
                `${data.material_area_m2} m² · ${data.material_tier}`
            );

            updateMaterialPriceMode(row);

            const sheetOutput = row.querySelector(
                '[data-sheet-price]'
            );

            if (sheetOutput) {
                sheetOutput.value = data.sheet_price;
            }

            if (
                !flag(row, 'process_manual')
                && (
                    row.dataset.processPending === '1'
                    || row.dataset.processOk !== '1'
                )
            ) {
                say(
                    row,
                    '[data-price-status]',
                    'Cena materiału ustalona. Oczekiwanie na proces.'
                );

                return;
            }

            const output = field(row, 'price');

            output.value = data.unit_price;

            output.title = (
    `Cały nakład — materiał: ${data.material_total} PLN; `
    + `praca: ${data.labor_total} PLN; `
    + `farba: ${data.ink_total} PLN (${data.ink_kg} kg); `
    + `dodatkowe koszty: ${data.extra_total} PLN.`
);

            say(row, '[data-price-status]', '');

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
                && isCurrent(priceRequests, row, controller)
            ) {
                say(
                    row,
                    '[data-price-status]',
                    'Nie udało się obliczyć ceny.'
                );
            }

        } finally {
            if (priceRequests.get(row) === controller) {
                priceRequests.delete(row);
            }
        }
    }

    // Przyciski w pozycjach

    rows.addEventListener('click', event => {
        const row = event.target.closest('[data-item]');

        if (!row) return;

        if (event.target.closest('[data-remove]')) {
    closeItemMenus();
    removeItem(row);

} else if (event.target.closest('[data-duplicate]')) {
    closeItemMenus();
    duplicateItem(row);

} else if (event.target.closest('[data-material]')) {
            activeMaterialRow = row;

            byId('materialQuery').value = '';

            materialModal.showModal();
            loadMaterials();

        } else if (event.target.closest('[data-work]')) {
            activeWorkRow = row;

            workRows.replaceChildren();
            workValue(row).forEach(addWork);

            byId('workStatus').textContent = stations.length
                ? ''
                : 'Brak stanowisk produkcyjnych. Uzupełnij kartotekę stanowisk.';

            byId('addWork').disabled = !stations.length;

            workModal.showModal();

        } else if (event.target.closest('[data-print]')) {
            activePrintRow = row;

            printRows.replaceChildren();
            byId('printStatus').textContent = '';

            getPrintColors(row).forEach(addPrintColor);

            printModal.showModal();

        } else if (event.target.closest('[data-auto-process]')) {
            setFlag(row, 'process_manual', false);

            markDirty();
            calculateProcess(row);

        } else if (
            event.target.closest('[data-material-price-auto]')
        ) {
            setFlag(row, 'material_price_manual', false);

            field(row, 'material_price').value = '';
            field(row, 'material_price').title = '';

            updateMaterialPriceMode(row);
            updateSheetPrice(row);

            markDirty();
            scheduleFinalPrice(row);
        }
    });

    // Zmiany wartości formularza

    function handleInput(event) {
        const input = event.target;

        if (input.name === 'labor_hour_cost') {
            items().forEach(scheduleFinalPrice);
            return;
        }

        const row = input.closest('[data-item]');

        if (!row) return;

        const name = inputName(input);

        if (name === 'hours') {
            setFlag(row, 'hours_manual', true);
            updateHoursState(row);
        }

        if (name === 'material_price') {
            setFlag(row, 'material_price_manual', true);

            input.title = '';
            updateMaterialPriceMode(row);
        }

        if (sheetSourceFields.has(name)) {
            queueSheet(row);

        } else if (
            [
                'quantity',
                'sheet_width',
                'sheet_length',
            ].includes(name)
        ) {
            queueProcess(row);
        }

        if (
            [
                'sheet_width',
                'sheet_length',
                'material_price',
            ].includes(name)
        ) {
            updateSheetPrice(row);
        }

        if (priceSourceFields.has(name)) {
            scheduleFinalPrice(row);
        }

        if (
            event.type === 'change'
            && name === 'packaging_type'
        ) {
            compactFefco(input);
        }
    }

    ['input', 'change'].forEach(type => {
        tableForm.addEventListener(type, markDirty);
        tableForm.addEventListener(type, handleInput);
    });

    // Zapis

    tableForm.addEventListener('submit', event => {
        const missing = items().find(
            row => !field(row, 'material').value
        );

        if (missing) {
            event.preventDefault();
            markDirty();

            byId('saveStatus').textContent = (
                'Wybierz materiał w każdej pozycji.'
            );

            missing.querySelector('[data-material]').focus();

            return;
        }

        const blocked = items().some(row => (
            row.dataset.sheetPending === '1'
            || (
                !flag(row, 'process_manual')
                && (
                    row.dataset.processPending === '1'
                    || row.dataset.processOk !== '1'
                )
            )
        ));

        if (blocked) {
            event.preventDefault();
            markDirty();

            byId('saveStatus').textContent = (
                'Poczekaj na obliczenia lub popraw błąd procesu. '
                + 'Możesz też ustawić stanowiska ręcznie.'
            );

            return;
        }

        if (!event.defaultPrevented) {
            dirty = false;
        }
    });

    window.addEventListener('beforeunload', event => {
        if (!dirty) return;

        event.preventDefault();
        event.returnValue = '';
    });

    function updateItemState(row) {
    row.dataset.decision = (
        field(row, 'decision').value || 'PENDING'
    );

    const costs = jsonList(row, 'extra_costs');
    const count = row.querySelector('[data-extra-count]');

    if (count) {
        count.textContent = costs.length
            ? ` (${costs.length})`
            : '';
    }
}

const extraModal = byId('extraCostsModal');
const extraRows = byId('extraCostsRows');

let activeExtraRow = null;

extraModal.querySelectorAll('[data-close]').forEach(button => {
    button.addEventListener(
        'click',
        () => extraModal.close()
    );
});

function addExtraCost(entry = {}) {
    const row = document.createElement('tr');

    const name = document.createElement('input');

    Object.assign(name, {
        type: 'text',
        required: true,
        maxLength: 255,
        placeholder: 'Np. transport, wykrojnik',
        value: entry.name ?? '',
    });

    name.dataset.extraName = '';
    name.setAttribute('aria-label', 'Nazwa kosztu');

    const amount = document.createElement('input');

    Object.assign(amount, {
        type: 'number',
        required: true,
        min: '0',
        max: '9999999999.99',
        step: '0.01',
        value: entry.amount ?? '0.00',
    });

    amount.dataset.extraAmount = '';

    amount.setAttribute(
        'aria-label',
        'Kwota za cały nakład w PLN'
    );

    const remove = document.createElement('button');

    Object.assign(remove, {
        type: 'button',
        className: 'qt-remove',
        textContent: '×',
    });

    remove.setAttribute('aria-label', 'Usuń koszt');

    remove.addEventListener('click', () => row.remove());

    [name, amount, remove].forEach(control => {
        row.insertCell().append(control);
    });

    extraRows.append(row);
}

byId('addExtraCost').addEventListener(
    'click',
    () => addExtraCost()
);

rows.addEventListener('click', event => {
    const row = event.target.closest('[data-item]');

    if (!row || row.dataset.deleted) return;

    const decision = event.target.closest(
        '[data-item-decision]'
    );

    if (decision) {
        field(row, 'decision').value = (
            decision.dataset.itemDecision
        );

        updateItemState(row);
        closeItemMenus();
        markDirty();

        return;
    }

    if (event.target.closest('[data-extra-costs]')) {
        activeExtraRow = row;

        extraRows.replaceChildren();

        jsonList(row, 'extra_costs').forEach(addExtraCost);

        byId('extraCostsStatus').textContent = '';

        closeItemMenus();
        extraModal.showModal();
    }
});

byId('extraCostsEditor').addEventListener('submit', event => {
    event.preventDefault();

    if (
        !event.currentTarget.reportValidity()
        || !activeExtraRow?.isConnected
        || activeExtraRow.dataset.deleted
    ) {
        return;
    }

    const costs = [...extraRows.rows].map(row => ({
        name: row.querySelector(
            '[data-extra-name]'
        ).value.trim(),

        amount: row.querySelector(
            '[data-extra-amount]'
        ).value,
    }));

    if (
        costs.length > 100
        || costs.some(cost => !cost.name)
    ) {
        byId('extraCostsStatus').textContent = (
            costs.length > 100
                ? 'Maksymalnie 100 dodatkowych kosztów.'
                : 'Uzupełnij nazwę każdego kosztu.'
        );

        return;
    }

    field(activeExtraRow, 'extra_costs').value = (
        JSON.stringify(costs)
    );

    updateItemState(activeExtraRow);
    scheduleFinalPrice(activeExtraRow);
    markDirty();

    extraModal.close();
});

    // Uruchomienie

    rows.querySelectorAll('[data-item]').forEach(row => {
    if (flag(row, 'DELETE')) {
        hideDeletedItem(row);
    }
});

syncItemForms();
refreshRows();
items().forEach(calculateProcess);
})();