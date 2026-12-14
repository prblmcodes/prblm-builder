"""Page form that applies the Layout tab's arrangement on Wagtail's own Save.

Set it as a builder-enabled page model's ``base_form_class`` and the Layout tab's
drag / reorder / add / delete ride along with the editor's Save draft / Publish —
there's no separate save step in the tab.

The Layout tab writes two hidden inputs into the page edit form:

- ``_pb_layout``   the desired sections, in order: ``[{type, id, new?, copy_from?}]``
- ``_pb_initial``  the ids present when the tab loaded (see ``layout.reconcile``)

On clean we rebuild the target StreamField from the submitted content (the Content
tab is the source of truth for each block's *value*) in the Layout tab's order.
If the hidden fields are absent (the editor never opened the Layout tab), nothing
changes — the native body is saved exactly as submitted.
"""
import json

from wagtail.admin.forms import WagtailAdminPageForm

from . import registry
from .layout import SettingsError, reconcile


class LayoutBuilderForm(WagtailAdminPageForm):
    def clean(self):
        cleaned = super().clean()
        raw = self.data.get("_pb_layout")
        if not raw:
            return cleaned
        field_name, stream_block = registry.stream_block_for(type(self.instance))
        if not stream_block or field_name not in cleaned:
            return cleaned
        try:
            layout = json.loads(raw)
            initial = json.loads(self.data.get("_pb_initial") or "[]")
        except (ValueError, TypeError):
            return cleaned
        if not isinstance(layout, list):
            return cleaned
        current_raw = list(cleaned[field_name].raw_data)
        try:
            new_raw = reconcile(stream_block, current_raw, layout, initial)
        except SettingsError as exc:
            for message in exc.messages:
                self.add_error(None, f"Section settings: {message}")
            return cleaned
        value = stream_block.to_python(new_raw)
        # Wagtail validated the submitted field before this point; the arranged sections
        # (new ones hold demo content) must pass the same validation before they're saved.
        known = {str(d.get("id")) for d in current_raw if d.get("id")}
        if not self._validate_arranged(field_name, stream_block, value, new_raw, known):
            return cleaned
        cleaned[field_name] = value
        return cleaned

    def _validate_arranged(self, field_name, stream_block, value, new_raw, known_ids):
        """Validate the arranged StreamField value the way Wagtail validates the field
        (required fields wait for Publish when saving a draft); add each problem as a form
        error naming the section. True when it's valid."""
        from django.core.exceptions import ValidationError

        from . import demo
        from .registry import block_label
        field = self.fields.get(field_name)
        deferred = getattr(field, "is_deferred_validation", False)
        # Newer Wagtail lets a draft leave required block fields empty (7.0 checks them all).
        can_defer = hasattr(stream_block, "clean_deferred")
        clean = stream_block.clean_deferred if can_defer and deferred else stream_block.clean
        try:
            clean(value)
            return True
        except ValidationError as exc:
            block_errors = getattr(exc, "block_errors", None) or {}
            for index, err in sorted(block_errors.items(), key=lambda kv: kv[0]):
                try:
                    item = new_raw[index]
                    t = item.get("type")
                    label = block_label(t, stream_block.child_blocks[t])
                except (IndexError, KeyError, TypeError, AttributeError):
                    item, label = {}, "a section"
                message = f"Section {index + 1} ({label}): {demo.describe_error(err)}"
                if str(item.get("id")) not in known_ids:
                    message += (" — the plugin couldn't fill in this new section. "
                                + ("Save a draft, then complete it on the Content tab — or remove it."
                                   if can_defer and not deferred else
                                   "Remove it, or add it from the Content tab instead."))
                self.add_error(None, message)
            for err in getattr(exc, "non_block_errors", None) or []:
                messages = getattr(err, "messages", None) or [str(err)]
                self.add_error(None, f"Sections: {' '.join(messages)}")
            if not block_errors and not getattr(exc, "non_block_errors", None):
                self.add_error(None, f"Sections: {' '.join(exc.messages)}")
            return False
