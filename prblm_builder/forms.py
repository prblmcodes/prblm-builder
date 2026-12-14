"""Page form for builder-enabled pages.

The builder edits the page's StreamField through Wagtail's own form, so Wagtail saves and
validates the sections itself. This form only remembers which new sections still hold the
plugin's demo content (for "Not edited yet", and so the Block library never borrows it).

The builder writes two hidden inputs into the edit form:

- ``_pb_seeded``  ``{section id: {"hash": …, "fields": {field: hash}}}`` — sections added
  from the palette, with the hashes of the demo content they were given;
- ``_pb_copies``  ``{section id: source section id}`` — duplicated / pasted sections.

A recorded hash is the *demo* content's, so a section the editor already changed before
the first save shows as edited right away.
"""
import json

from wagtail.admin.forms import WagtailAdminPageForm

from . import registry


def _json(data, name):
    try:
        value = json.loads(data.get(name) or "{}")
    except (ValueError, TypeError):
        return {}
    return value if isinstance(value, dict) else {}


class LayoutBuilderForm(WagtailAdminPageForm):
    def save(self, commit=True):
        page = super().save(commit=commit)
        try:
            self._record_seeded()
        except Exception:
            pass
        return page

    def _record_seeded(self):
        from . import demo
        seeded = _json(self.data, "_pb_seeded")
        copies = _json(self.data, "_pb_copies")
        if not seeded and not copies:
            return
        field_name, stream_block = registry.stream_block_for(type(self.instance))
        value = self.cleaned_data.get(field_name) if field_name else None
        if value is None:
            return
        by_id = {str(d.get("id")): d for d in value.raw_data if d.get("id")}
        for sid, info in seeded.items():
            if sid in by_id and isinstance(info, dict) and info.get("hash"):
                demo.record_seeded_hashes(sid, str(info["hash"]), info.get("fields") or {})
        # A copy of untouched demo content is untouched demo content too.
        for sid, source in copies.items():
            item = by_id.get(sid)
            if item is None or sid in seeded:
                continue
            block = stream_block.child_blocks.get(item.get("type"))
            record = demo.seeded_record(source)
            if block is not None and record and demo.content_hash(block, item.get("value")) == record[0]:
                demo.record_seeded_hashes(sid, record[0], record[1])
