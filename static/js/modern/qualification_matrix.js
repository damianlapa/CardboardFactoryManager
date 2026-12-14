document.addEventListener("DOMContentLoaded", () => {

    const modal = document.getElementById(
        "matrixSettingsModal"
    );

    if (!modal) {
        return;
    }

    const openButtons = document.querySelectorAll(
        "#openMatrixSettings, [data-open-matrix-settings]"
    );

    const closeButtons = modal.querySelectorAll(
        "[data-close-matrix-settings]"
    );

    const checkboxes = modal.querySelectorAll(
        'input[name="hidden_workstations"]'
    );

    const showAllButton = document.getElementById(
        "showAllWorkstations"
    );

    const hideAllButton = document.getElementById(
        "hideAllWorkstations"
    );

    let previousState = [];
    let activeButton = null;

    function openModal(button) {

        activeButton = button;

        previousState = Array.from(
            checkboxes,
            checkbox => checkbox.checked
        );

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

        modal.querySelector("button")?.focus();
    }

    function closeModal() {

        // Anulowanie przywraca poprzednie ustawienia.
        checkboxes.forEach((checkbox, index) => {
            checkbox.checked = previousState[index];
        });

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
    }

    openButtons.forEach(button => {

        button.addEventListener("click", () => {
            openModal(button);
        });

    });

    closeButtons.forEach(button => {

        button.addEventListener(
            "click",
            closeModal
        );

    });

    showAllButton?.addEventListener("click", () => {

        checkboxes.forEach(checkbox => {
            checkbox.checked = false;
        });

    });

    hideAllButton?.addEventListener("click", () => {

        checkboxes.forEach(checkbox => {
            checkbox.checked = true;
        });

    });

    document.addEventListener("keydown", event => {

        if (!modal.classList.contains(
            "employee-modal--open"
        )) {
            return;
        }

        if (event.key === "Escape") {
            closeModal();
        }

        if (event.key === "Tab") {

            const focusable = Array.from(
                modal.querySelectorAll(
                    'button:not([disabled]), input:not([type="hidden"]):not([disabled])'
                )
            );

            if (!focusable.length) {
                return;
            }

            const first = focusable[0];
            const last = focusable[focusable.length - 1];

            if (
                event.shiftKey &&
                document.activeElement === first
            ) {
                event.preventDefault();
                last.focus();
            } else if (
                !event.shiftKey &&
                document.activeElement === last
            ) {
                event.preventDefault();
                first.focus();
            }

        }

    });

});