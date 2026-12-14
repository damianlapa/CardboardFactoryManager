document.addEventListener("DOMContentLoaded", () => {

    // ======================================================
    // WORKSTATION SETTINGS
    // ======================================================

    initializeMatrixSettings({
        modalId: "matrixSettingsModal",

        openSelector:
            "#openMatrixSettings, [data-open-matrix-settings]",

        closeSelector:
            "[data-close-matrix-settings]",

        checkboxName: "hidden_workstations",

        showAllId: "showAllWorkstations",

        hideAllId: "hideAllWorkstations",
    });


    // ======================================================
    // EMPLOYEE SETTINGS
    // ======================================================

    initializeMatrixSettings({
        modalId: "matrixEmployeeSettingsModal",

        openSelector:
            "#openMatrixEmployeeSettings",

        closeSelector:
            "[data-close-matrix-employee-settings]",

        checkboxName: "hidden_employees",

        showAllId: "showAllEmployees",

        hideAllId: "hideAllEmployees",

        searchId: "matrixEmployeeSearch",

        optionSelector: "[data-employee-option]",

        counterId: "matrixEmployeeCounter",
    });

});


// ==========================================================
// MATRIX SETTINGS MODAL
// ==========================================================

function initializeMatrixSettings(config) {

    const modal = document.getElementById(
        config.modalId
    );

    if (!modal) {
        return;
    }


    // ======================================================
    // DOM ELEMENTS
    // ======================================================

    const openButtons = document.querySelectorAll(
        config.openSelector
    );

    const closeButtons = modal.querySelectorAll(
        config.closeSelector
    );

    const checkboxes = Array.from(
        modal.querySelectorAll(
            `input[name="${config.checkboxName}"]`
        )
    );

    const showAllButton = document.getElementById(
        config.showAllId
    );

    const hideAllButton = document.getElementById(
        config.hideAllId
    );

    const searchInput = config.searchId
        ? document.getElementById(config.searchId)
        : null;

    const counter = config.counterId
        ? document.getElementById(config.counterId)
        : null;

    const options = config.optionSelector
        ? modal.querySelectorAll(config.optionSelector)
        : [];

    const form = modal.querySelector("form");

    let previousState = [];

    let activeButton = null;


    // ======================================================
    // MODAL STATE
    // ======================================================

    function isModalOpen() {

        return modal.classList.contains(
            "employee-modal--open"
        );

    }


    // ======================================================
    // COUNTER
    // ======================================================

    function updateCounter() {

        if (!counter) {
            return;
        }

        const hiddenCount = checkboxes.filter(
            checkbox => checkbox.checked
        ).length;

        const visibleCount = (
            checkboxes.length - hiddenCount
        );

        counter.textContent = (
            `Widoczni: ${visibleCount} z ${checkboxes.length}`
        );

    }


    // ======================================================
    // SEARCH
    // ======================================================

    function normalizeText(value) {

        return String(value || "")
            .toLocaleLowerCase("pl")
            .normalize("NFD")
            .replace(/[\u0300-\u036f]/g, "")
            .replace(/ł/g, "l")
            .replace(/\s+/g, " ")
            .trim();

    }


    function filterOptions() {

        if (!searchInput) {
            return;
        }

        const query = normalizeText(
            searchInput.value
        );

        const searchTerms = query
            .split(" ")
            .filter(Boolean);

        options.forEach(option => {

            const name = option.querySelector(
                ".matrix-employee-option-name"
            );

            const text = normalizeText(
                name?.textContent || ""
            );

            const matches = searchTerms.every(
                term => text.includes(term)
            );

            option.hidden = !matches;

        });

    }


    function resetSearch() {

        if (!searchInput) {
            return;
        }

        searchInput.value = "";

        filterOptions();

    }


    // ======================================================
    // CHECKBOXES
    // ======================================================

    function setAllCheckboxes(checked) {

        checkboxes.forEach(checkbox => {

            checkbox.checked = checked;

        });

        updateCounter();

    }


    function saveCheckboxState() {

        previousState = checkboxes.map(
            checkbox => checkbox.checked
        );

    }


    function restoreCheckboxState() {

        checkboxes.forEach((checkbox, index) => {

            checkbox.checked = previousState[index];

        });

        updateCounter();

    }


    // ======================================================
    // OPEN MODAL
    // ======================================================

    function openModal(button) {

        if (isModalOpen()) {
            return;
        }

        activeButton = button;

        saveCheckboxState();

        resetSearch();

        modal.classList.add(
            "employee-modal--open"
        );

        modal.setAttribute(
            "aria-hidden",
            "false"
        );

        document.body.classList.add(
            "employee-modal-open"
        );

        updateCounter();

        if (searchInput) {

            searchInput.focus();

        } else {

            const firstButton = modal.querySelector(
                "button:not([disabled])"
            );

            firstButton?.focus();

        }

    }


    // ======================================================
    // CLOSE MODAL
    // ======================================================

    function closeModal() {

        if (!isModalOpen()) {
            return;
        }

        // Przywrócenie ustawień sprzed otwarcia modala.

        restoreCheckboxState();

        resetSearch();

        modal.classList.remove(
            "employee-modal--open"
        );

        modal.setAttribute(
            "aria-hidden",
            "true"
        );

        document.body.classList.remove(
            "employee-modal-open"
        );

        activeButton?.focus();

        activeButton = null;

    }


    // ======================================================
    // OPEN BUTTONS
    // ======================================================

    openButtons.forEach(button => {

        button.addEventListener("click", event => {

            event.preventDefault();

            openModal(button);

        });

    });


    // ======================================================
    // CLOSE BUTTONS
    // ======================================================

    closeButtons.forEach(button => {

        button.addEventListener("click", event => {

            event.preventDefault();

            closeModal();

        });

    });


    // ======================================================
    // SHOW ALL
    // ======================================================

    showAllButton?.addEventListener("click", () => {

        setAllCheckboxes(false);

    });


    // ======================================================
    // HIDE ALL
    // ======================================================

    hideAllButton?.addEventListener("click", () => {

        setAllCheckboxes(true);

    });


    // ======================================================
    // CHECKBOX CHANGE
    // ======================================================

    checkboxes.forEach(checkbox => {

        checkbox.addEventListener(
            "change",
            updateCounter
        );

    });


    // ======================================================
    // SEARCH EVENTS
    // ======================================================

    searchInput?.addEventListener(
        "input",
        filterOptions
    );


    // Enter w wyszukiwarce nie wysyła formularza.

    searchInput?.addEventListener("keydown", event => {

        if (event.key === "Enter") {

            event.preventDefault();

        }

    });


    // ======================================================
    // FORM SUBMIT
    // ======================================================

    form?.addEventListener("submit", () => {

        const submitButton = form.querySelector(
            'button[type="submit"]'
        );

        if (!submitButton) {
            return;
        }

        submitButton.disabled = true;

        submitButton.innerHTML = `
            <i class="fa-solid fa-spinner fa-spin"></i>
            Zapisywanie...
        `;

    });


    // ======================================================
    // KEYBOARD SUPPORT
    // ======================================================

    document.addEventListener("keydown", event => {

        if (!isModalOpen()) {
            return;
        }


        // ESCAPE

        if (event.key === "Escape") {

            event.preventDefault();

            closeModal();

            return;

        }


        // FOCUS TRAP

        if (event.key !== "Tab") {
            return;
        }

        const focusableElements = Array.from(
            modal.querySelectorAll(`
                button:not([disabled]),
                input:not([type="hidden"]):not([disabled]),
                select:not([disabled]),
                textarea:not([disabled]),
                a[href],
                [tabindex]:not([tabindex="-1"])
            `)
        ).filter(element => {

            return (
                element.getClientRects().length > 0
            );

        });

        if (!focusableElements.length) {

            event.preventDefault();

            return;

        }

        const firstElement = focusableElements[0];

        const lastElement = focusableElements[
            focusableElements.length - 1
        ];


        if (
            event.shiftKey &&
            (
                document.activeElement === firstElement ||
                !modal.contains(document.activeElement)
            )
        ) {

            event.preventDefault();

            lastElement.focus();

        } else if (
            !event.shiftKey &&
            (
                document.activeElement === lastElement ||
                !modal.contains(document.activeElement)
            )
        ) {

            event.preventDefault();

            firstElement.focus();

        }

    });


    // ======================================================
    // INITIALIZATION
    // ======================================================

    updateCounter();

}