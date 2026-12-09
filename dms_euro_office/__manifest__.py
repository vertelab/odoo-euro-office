{
    "name": "DMS Euro-Office Bridge",
    "summary": "Open DMS files in Euro-Office DocumentServer",
    "description": """
Adds an "Open in Euro-Office" button to DMS file views (kanban, form, list),
and lets the shared "New document" wizard start from a fillable Euro-Office
form.

Uses the Euro-Office DocumentServer connector for real-time collaborative
editing of office documents stored in DMS.

WHY THE WIZARD HOOK LIVES HERE
==============================
`dms_excalidraw` owns the "New document" wizard (`dms.document.wizard`) and
the creator registry (`dms.document.creator`), but it must not name
`euro_office.odoo.templates` -- that model belongs to `euro_office_templates`,
and a whiteboard-only deployment must not depend on the office stack.

The cost of naming it anyway was measured on 2026-12-09: Odoo logged "Field
dms.document.wizard.office_template_id with unknown comodel_name
'euro_office.odoo.templates'", swapped the comodel for its `_unknown` stub,
and every read of the form raised `AttributeError: '_unknown' object has no
attribute 'id'`. Since the web client reads the whole form on each onchange,
the dialog could not be opened at all -- for whiteboards and office documents
too.

So the field, the `office_form` source and its handling live here, where the
model resolves and where Euro-Office is a hard dependency:

    office_template_id            the field
    _selection_template_source()  adds `office_form` with super()
    _template_for_creator()       handles `office_form`, delegates the rest

The creation itself is already in `dms_document_office`: its
`_create_office()` has a branch for `euro_office.odoo.templates` and reads the
form's `attachment_id`. Nothing is duplicated here.
""",
    "author": "Vertel Sverige AB",
    "website": "https://vertel.se",
    "category": "Productivity",
    "version": "18.0.1.1.0",
    "depends": ["dms", "dms_excalidraw", "dms_document_office", "euro_office", "euro_office_templates"],
    "data": [
        "views/dms_file_views.xml",
        "views/dms_document_wizard_views.xml",
        "security/ir.model.access.csv",
    ],
    "license": "LGPL-3",
    "installable": True,
    "application": False,
}
