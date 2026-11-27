/** @odoo-module **/

// Esy Slider field widget — a gradual (step-by-step) numeric control.
//
// Odoo 19 core has NO slider/range field widget (verified: the fields
// directory under addons/web/static/src/views/fields/ contains no
// slider or range widget), and the user asked to control the Launcher
// size «بالتدريج» (gradually, in gradations) instead of only
// Small/Medium/Large presets. So this module defines its own tiny
// widget, modelled on core's ColorField (addons/web/static/src/views/
// fields/color/color_field.js): a Component with standardFieldProps,
// registered in the "fields" registry with supportedTypes ["integer"].
//
// It renders a native <input type="range"> (min 50, max 150, step 5)
// plus the current value as a percentage. Dragging updates the label
// live (local state only); the value is committed to the record on
// "change" (when the drag ends / the input loses focus), so dragging
// does not fire an onchange RPC on every step — the form's @api.
// onchange on the field then syncs the preset, exactly as if the
// value had been typed. In readonly mode it shows just the value.
import { Component, onWillUpdateProps, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

function _clampPct(raw) {
    if (typeof raw === "number" && Number.isFinite(raw)) {
        return Math.max(50, Math.min(150, Math.round(raw)));
    }
    return 100;
}

export class EsySliderField extends Component {
    static template = "esy_home_fullscreen.EsySliderField";
    static props = {
        ...standardFieldProps,
    };

    setup() {
        this.state = useState({ display: this.value });
        // Keep the label in sync when the value changes from OUTSIDE
        // the slider — e.g. the user clicks a Small/Medium/Large
        // preset, whose onchange sets this field: the parent then
        // re-renders with new props, and the slider must show the new
        // value instead of the stale dragged one.
        onWillUpdateProps((nextProps) => {
            this.state.display = _clampPct(nextProps.record.data[nextProps.name]);
        });
    }

    get value() {
        return _clampPct(this.props.record.data[this.props.name]);
    }

    get displayLabel() {
        return `${this.state.display}%`;
    }

    onInput(ev) {
        // Live label only — do not write the record on every step.
        const parsed = parseInt(ev.target.value, 10);
        if (!Number.isNaN(parsed)) {
            this.state.display = parsed;
        }
    }

    onChange(ev) {
        const parsed = parseInt(ev.target.value, 10);
        if (Number.isNaN(parsed)) {
            return;
        }
        const clamped = Math.max(50, Math.min(150, parsed));
        this.state.display = clamped;
        this.props.record.update({ [this.props.name]: clamped });
    }
}

export const esySliderField = {
    component: EsySliderField,
    supportedTypes: ["integer"],
};

registry.category("fields").add("esy_slider", esySliderField);
