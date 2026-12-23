import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";

const PAD_SCALE = 2;

/**
 * Client portal behavior: modals, signature pads, project switch and clickable rows.
 * Signing posts a regular form; the server re-checks access, version and signer rights.
 */
export class SwdPortal extends Interaction {
    static selector = ".swd-portal";

    dynamicContent = {
        _document: { "t-on-keydown": this.onKeydown },
        _window: { "t-on-pageshow": this.onPageShow },
        "[data-cds-loading]": { "t-on-click": this.onLoadingClick },
        "form[data-swd-busy]": { "t-on-submit": this.onBusySubmit },
        ".swd-carbon .swd-field input, .swd-carbon .swd-field select, .swd-carbon .swd-field textarea": {
            "t-on-invalid": this.onFieldInvalid,
            "t-on-blur": this.onFieldBlur,
            "t-on-input": this.onFieldInput,
        },
        "[data-swd-open]": { "t-on-click": this.onOpenModal },
        "[data-swd-close]": { "t-on-click": this.onCloseModal },
        ".swd-veil": { "t-on-click": this.onVeilClick },
        "[data-swd-clear]": { "t-on-click": this.onClearPad },
        "[data-swd-sign-form]": { "t-on-submit": this.onSignSubmit },
        "[data-swd-switch]": { "t-on-change": this.onSwitchProject },
        "tr[data-href]": { "t-on-click": this.onRowClick },
        "[data-swd-filter]": { "t-on-click": this.onFilter },
        ".swd-pad": {
            "t-on-pointerdown": this.onPadDown,
            "t-on-pointermove": this.onPadMove,
            "t-on-pointerup": this.onPadUp,
            "t-on-pointerleave": this.onPadUp,
        },
    };

    setup() {
        this.pads = new WeakMap();
    }

    start() {
        // En el teléfono el menú es una fila que se desplaza: la página actual debe quedar a la vista.
        const nav = this.el.querySelector(".swd-nav");
        const current = nav?.querySelector(".sel");
        if (current) {
            nav.scrollLeft = current.offsetLeft - nav.offsetLeft - (nav.clientWidth - current.offsetWidth) / 2;
        }
    }

    /** Un mismo filtro para el alzado y la tabla; sin animación, porque se usa muchas veces seguidas. */
    onFilter(ev) {
        const stage = ev.currentTarget.dataset.swdFilter;
        for (const button of this.el.querySelectorAll("[data-swd-filter]")) {
            button.setAttribute("aria-pressed", String(button === ev.currentTarget));
        }
        for (const item of this.el.querySelectorAll("[data-swd-stage]")) {
            item.hidden = stage !== "all" && item.dataset.swdStage !== stage;
        }
    }

    /** Respuesta inmediata al clic y sin doble envío mientras carga la página siguiente. */
    onLoadingClick(ev) {
        const button = ev.currentTarget;
        if (ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.button === 1) {
            return;
        }
        if (button.classList.contains("is-loading")) {
            ev.preventDefault();
            return;
        }
        button.classList.add("is-loading");
        button.setAttribute("aria-busy", "true");
    }

    /** Formulario válido enviado: el botón muestra carga y no admite un segundo envío. */
    onBusySubmit(ev) {
        const button = ev.submitter || ev.currentTarget.querySelector("[type='submit']");
        if (!button) {
            return;
        }
        if (button.classList.contains("is-loading")) {
            ev.preventDefault();
            return;
        }
        button.classList.add("is-loading");
        button.setAttribute("aria-busy", "true");
    }

    /** Error junto al campo en lugar del globo del navegador; lo escrito se conserva. */
    onFieldInvalid(ev) {
        ev.preventDefault();
        const field = ev.currentTarget.closest(".swd-field");
        const form = ev.currentTarget.form;
        field?.classList.add("is-invalid");
        ev.currentTarget.setAttribute("aria-invalid", "true");
        const first = form?.querySelector(":invalid");
        if (first === ev.currentTarget) {
            ev.currentTarget.focus();
        }
    }

    /** Se valida al salir del campo, solo si el usuario ya escribió algo. */
    onFieldBlur(ev) {
        const input = ev.currentTarget;
        if (input.type !== "checkbox" && input.value !== "") {
            this.markField(input);
        }
    }

    onFieldInput(ev) {
        const input = ev.currentTarget;
        if (input.closest(".swd-field")?.classList.contains("is-invalid")) {
            this.markField(input);
        }
    }

    markField(input) {
        const valid = input.checkValidity();
        input.closest(".swd-field")?.classList.toggle("is-invalid", !valid);
        input.toggleAttribute("aria-invalid", !valid);
    }

    /** Al volver con el botón Atrás, la página sale de caché: se quita el estado de carga. */
    onPageShow() {
        for (const button of this.el.querySelectorAll(".is-loading[data-cds-loading], form[data-swd-busy] .is-loading")) {
            button.classList.remove("is-loading");
            button.removeAttribute("aria-busy");
        }
    }

    onOpenModal(ev) {
        const veil = this.el.querySelector(ev.currentTarget.dataset.swdOpen);
        if (!veil) {
            return;
        }
        veil.classList.add("on");
        veil.querySelectorAll(".swd-pad").forEach((canvas) => this.initPad(canvas));
        // Lleva el foco al primer campo para teclado y lectores de pantalla.
        this.returnFocus = ev.currentTarget;
        veil.querySelector("input:not([type='hidden']), select, textarea")?.focus();
    }

    restoreFocus() {
        this.returnFocus?.focus();
        this.returnFocus = null;
    }

    onCloseModal(ev) {
        ev.currentTarget.closest(".swd-veil")?.classList.remove("on");
        this.restoreFocus();
    }

    onVeilClick(ev) {
        if (ev.target === ev.currentTarget) {
            ev.currentTarget.classList.remove("on");
            this.restoreFocus();
        }
    }

    onKeydown(ev) {
        const veil = this.el.querySelector(".swd-veil.on");
        if (!veil) {
            return;
        }
        if (ev.key === "Escape") {
            veil.classList.remove("on");
            this.restoreFocus();
        } else if (ev.key === "Tab") {
            this.keepFocusInside(veil, ev);
        }
    }

    /** Mientras la ventana está abierta, Tab recorre solo sus controles. */
    keepFocusInside(veil, ev) {
        const items = [...veil.querySelectorAll("button, input:not([type='hidden']), select, textarea, a[href]")]
            .filter((item) => !item.disabled && item.offsetParent);
        const edge = ev.shiftKey ? items[0] : items.at(-1);
        if (items.length && (document.activeElement === edge || !veil.contains(document.activeElement))) {
            ev.preventDefault();
            (ev.shiftKey ? items.at(-1) : items[0]).focus();
        }
    }

    onSwitchProject(ev) {
        window.location.assign(ev.currentTarget.value);
    }

    onRowClick(ev) {
        // Buttons and links inside the row keep their own behavior.
        if (ev.target.closest("a, button")) {
            return;
        }
        window.location.assign(ev.currentTarget.dataset.href);
    }

    initPad(canvas) {
        const box = canvas.getBoundingClientRect();
        canvas.width = box.width * PAD_SCALE;
        canvas.height = box.height * PAD_SCALE;
        const ctx = canvas.getContext("2d");
        ctx.scale(PAD_SCALE, PAD_SCALE);
        ctx.lineWidth = 2;
        ctx.lineCap = "round";
        ctx.lineJoin = "round";
        ctx.strokeStyle = getComputedStyle(this.el).getPropertyValue("--swd-ink").trim() || "#12324A";
        this.pads.set(canvas, { ctx, drawing: false, inked: false });
    }

    padPoint(canvas, ev) {
        const box = canvas.getBoundingClientRect();
        return [ev.clientX - box.left, ev.clientY - box.top];
    }

    onPadDown(ev) {
        const pad = this.pads.get(ev.currentTarget);
        if (!pad) {
            return;
        }
        ev.currentTarget.setPointerCapture(ev.pointerId);
        const [x, y] = this.padPoint(ev.currentTarget, ev);
        pad.drawing = true;
        pad.inked = true;
        pad.ctx.beginPath();
        pad.ctx.moveTo(x, y);
    }

    onPadMove(ev) {
        const pad = this.pads.get(ev.currentTarget);
        if (!pad || !pad.drawing) {
            return;
        }
        const [x, y] = this.padPoint(ev.currentTarget, ev);
        pad.ctx.lineTo(x, y);
        pad.ctx.stroke();
    }

    onPadUp(ev) {
        const pad = this.pads.get(ev.currentTarget);
        if (pad) {
            pad.drawing = false;
        }
    }

    onClearPad(ev) {
        const canvas = ev.currentTarget.closest("form").querySelector(".swd-pad");
        const pad = this.pads.get(canvas);
        if (pad) {
            pad.ctx.clearRect(0, 0, canvas.width, canvas.height);
            pad.inked = false;
        }
    }

    onSignSubmit(ev) {
        const form = ev.currentTarget;
        const canvas = form.querySelector(".swd-pad");
        const pad = this.pads.get(canvas);
        const error = form.querySelector("[data-swd-pad-error]");
        if (!pad || !pad.inked) {
            ev.preventDefault();
            error.textContent = _t("Draw your signature before continuing.");
            error.classList.remove("d-none");
            return;
        }
        form.querySelector("input[name='signature']").value = canvas.toDataURL("image/png");
        // Un segundo toque no debe enviar la firma dos veces.
        const submit = form.querySelector("[data-swd-submit]");
        if (submit) {
            submit.textContent = _t("Signing…");
            submit.classList.add("is-loading");
            submit.setAttribute("aria-busy", "true");
            submit.disabled = true;
        }
    }
}

registry.category("public.interactions").add("swd_portal.portal", SwdPortal);
