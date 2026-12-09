# -*- coding: utf-8 -*-
"""Euro-Office fillable forms as a starting point in the "New document" wizard.

WHY THIS LIVES HERE AND NOT IN `dms_excalidraw`
===============================================
`dms_excalidraw` owns the wizard (`dms.document.wizard`) and the creator
registry (`dms.document.creator`), but it must not name
`euro_office.odoo.templates`: that model belongs to `euro_office_templates`,
and a whiteboard-only deployment must not depend on the office stack.

The cost of naming it anyway was measured on 2026-12-09. `dms_excalidraw`
declared the field regardless. Odoo logged

    Field dms.document.wizard.office_template_id with unknown comodel_name
    'euro_office.odoo.templates'

and replaced the comodel with its `_unknown` stub. Every read of the form then
raised `AttributeError: '_unknown' object has no attribute 'id'` — and because
the web client reads the WHOLE form on each onchange, the "New document"
dialog could not be opened at all, for whiteboards and office documents too.

So the field comes back here, in the module that can resolve the model and that
is only installed where Euro-Office is. Three overrides, no copy of the
creation logic:

    office_template_id              the field, with a comodel this module owns
    _selection_template_source()    adds `office_form` with `super()`
    _template_for_creator()         handles `office_form`, delegates the rest

The creation itself is already in `dms_document_office`: `_create_office()` has
a branch for `euro_office.odoo.templates` and reads the form's `attachment_id`.

WHY THE SOURCE IS CONDITIONAL, AND WHY THE TYPE CLEARS IT
=========================================================
A Euro-Office form is a fillable PDF form. It is meaningful only for a document
type that an office creator can produce — `dms_document_office` registers
`docx`, `xlsx` and `pptx`. Offering `office_form` in a database where those
creators do not exist would be a radio button that leads nowhere, so the source
is added only when an office creator is registered.

The reverse mistake is worse: a whiteboard creator reads `template.content`,
which a `euro_office.odoo.templates` record does not have. Passing a form to it
would raise `AttributeError` deep in `_create_whiteboard`. The type onchange
therefore drops the form when the selected type is not an office type, and
`_template_for_creator()` refuses it as a second line of defence.
"""

from odoo import _, api, fields, models
from odoo.exceptions import UserError

# The extensions a Euro-Office form can start. Kept as extensions rather than
# creator keys so the check does not depend on which module registered them.
OFFICE_EXTENSIONS = {"docx", "xlsx", "pptx"}


class DmsDocumentWizard(models.TransientModel):
    _inherit = "dms.document.wizard"

    office_template_id = fields.Many2one(
        "euro_office.odoo.templates",
        string="Euro-Office form template",
        help="A fillable PDF form from Euro-Office Templates. The form is "
        "used as the starting point; filling it in is done in the editor.",
    )

    @api.model
    def _selection_template_source(self):
        """Add `office_form`, but only where an office creator exists.

        Without `dms_document_office` there is no `docx`/`xlsx`/`pptx` creator
        to hand a form to, and the option would be a dead end.
        """
        sources = super()._selection_template_source()
        creators = self.env["dms.document.creator"].get_creators()
        if any(c["extension"] in OFFICE_EXTENSIONS for c in creators):
            sources.append(("office_form", _("Euro-Office form")))
        return sources

    @api.onchange("document_type")
    def _onchange_document_type(self):
        """Drop a form that the selected type cannot start from.

        `super()` drops a mismatched DMS template; this does the same for the
        form. Without it, switching to Whiteboard after choosing a form would
        hand the form to `_create_whiteboard`, which expects `content`.
        """
        result = super()._onchange_document_type()
        if self.office_template_id and self.document_type not in OFFICE_EXTENSIONS:
            self.office_template_id = False
        return result

    @api.onchange("template_source")
    def _onchange_template_source(self):
        """Clear the form when another source is chosen.

        `super()` clears `template_id`; this only has to clear the field this
        module added. Both run because Odoo calls the whole onchange chain.
        """
        result = super()._onchange_template_source()
        if self.template_source != "office_form":
            self.office_template_id = False
        return result

    def _template_for_creator(self):
        """Hand the chosen form to the creator; let `super()` do the rest."""
        if self.template_source == "office_form":
            if not self.office_template_id:
                raise UserError(
                    _("Choose a Euro-Office form, or switch to a blank document.")
                )
            if self.document_type not in OFFICE_EXTENSIONS:
                raise UserError(
                    _(
                        "A Euro-Office form can only start a Word, Excel or "
                        "PowerPoint document — not “%(type)s”.",
                        type=self.document_type,
                    )
                )
            return self.office_template_id
        return super()._template_for_creator()
