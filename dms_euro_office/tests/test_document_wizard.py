# -*- coding: utf-8 -*-
"""The Euro-Office form source in the shared "New document" wizard.

WHY THIS FILE EXISTS
====================
The field for this lived in `dms_excalidraw` once, naming a model that module
does not depend on. Odoo logged

    Field dms.document.wizard.office_template_id with unknown comodel_name
    'euro_office.odoo.templates'

and swapped the comodel for its `_unknown` stub, so every read of the form
raised `AttributeError: '_unknown' object has no attribute 'id'` — and the
whole "New document" dialog became unopenable, for whiteboards and office
documents too (wellanderswardrobe-stage, 2026-12-09).

The first test here is that regression, stated as a contract: no relational
field on the wizard may resolve to `_unknown`. It stays valid when a future
module adds a field of its own.

The rest pin down the two failure modes that a moved field invites:

    a source offered where no creator can use it   (`office_form` without
                                                    docx/xlsx/pptx)
    a form handed to a creator that cannot read it  (whiteboard + form)
"""

import base64

from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.base.tests.common import BaseCommon


@tagged("post_install", "-at_install")
class TestEuroOfficeFormSource(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.wizard_model = cls.env["dms.document.wizard"]
        cls.storage_model = cls.env["dms.storage"]
        cls.directory_model = cls.env["dms.directory"]
        cls.storage = cls.storage_model.create(
            {"name": "Euro-Office Forms", "save_type": "file"}
        )
        cls.directory = cls.directory_model.create(
            {
                "name": "Protokoll",
                "is_root_directory": True,
                "storage_id": cls.storage.id,
            }
        )

    def _make_form(self, name="Formulär"):
        """Create a `euro_office.odoo.templates` record with an attachment.

        `create()` demands `template_model_id` and fills the attachment from
        the default PDF template, so the form always has a file to copy. No
        DocumentServer is contacted for a PDF that is already a form.
        """
        model = self.env["ir.model"].search([("model", "=", "res.partner")], limit=1)
        return self.env["euro_office.odoo.templates"].create(
            {"name": name, "template_model_id": model.id}
        )

    def _wizard(self, **values):
        base = {"directory_id": self.directory.id, "name": "Dokument"}
        base.update(values)
        return self.wizard_model.create(base)

    # ------------------------------------------------------------------
    # The regression the move was made to avoid
    # ------------------------------------------------------------------
    def test_no_field_points_at_a_missing_comodel(self):
        """No relational field on the wizard resolves to `_unknown`.

        `_unknown` is Odoo's stub for a comodel absent from the registry.
        Reading such a field raises, and the form cannot be rendered at all.
        """
        broken = [
            name
            for name, field in self.wizard_model._fields.items()
            if getattr(field, "relational", False)
            and field.comodel_name == "_unknown"
        ]
        self.assertEqual(
            broken,
            [],
            "wizard fields naming a model that is not installed: %s"
            % ", ".join(broken),
        )

    def test_the_form_can_be_read(self):
        """Reading every stored field does not raise."""
        wizard = self._wizard()
        values = wizard.read(list(self.wizard_model._fields))
        self.assertEqual(values[0]["id"], wizard.id)

    # ------------------------------------------------------------------
    # The source is offered
    # ------------------------------------------------------------------
    def test_office_form_source_is_offered(self):
        """`office_form` appears when an office creator is registered."""
        sources = [key for key, _label in self.wizard_model._selection_template_source()]
        self.assertIn("office_form", sources)
        self.assertIn("blank", sources)
        self.assertIn("dms", sources)

    # ------------------------------------------------------------------
    # The form is actually used
    # ------------------------------------------------------------------
    def test_form_starts_an_office_document(self):
        """A form becomes the content of the new document."""
        form = self._make_form()
        wizard = self._wizard(
            name="Fran formulär",
            document_type="docx",
            template_source="office_form",
            office_template_id=form.id,
        )
        self.assertEqual(wizard._template_for_creator(), form)

        action = wizard.action_create()
        self.assertEqual(action["type"], "ir.actions.act_url")
        self.assertTrue(action["url"].startswith("/dms_euro_office/open/"))

        created = self.env["dms.file"].search([], order="id desc", limit=1)
        self.assertEqual(created.name, "Fran formulär.docx")
        self.assertEqual(
            base64.b64decode(created.content or b""),
            base64.b64decode(form.attachment_id.datas),
            "the new document must carry the form's bytes",
        )

    # ------------------------------------------------------------------
    # Guard: a form without a choice
    # ------------------------------------------------------------------
    def test_form_source_without_a_form_raises(self):
        """Choosing `office_form` and no form is a user error, not a crash."""
        wizard = self._wizard(document_type="docx", template_source="office_form")
        with self.assertRaises(UserError):
            wizard._template_for_creator()

    # ------------------------------------------------------------------
    # Guard: a form is not a whiteboard template
    # ------------------------------------------------------------------
    def test_form_cannot_start_a_whiteboard(self):
        """A form handed to the whiteboard creator is refused.

        The whiteboard creator reads `template.content`, which a
        `euro_office.odoo.templates` record does not have — the failure would
        otherwise be an AttributeError deep in `_create_whiteboard`.
        """
        form = self._make_form()
        wizard = self._wizard(
            document_type="excalidraw",
            template_source="office_form",
            office_template_id=form.id,
        )
        with self.assertRaises(UserError):
            wizard._template_for_creator()

    def test_changing_type_drops_the_form(self):
        """Switching to a non-office type clears the chosen form."""
        form = self._make_form()
        wizard = self._wizard(
            document_type="docx",
            template_source="office_form",
            office_template_id=form.id,
        )
        wizard.document_type = "excalidraw"
        wizard._onchange_document_type()
        self.assertFalse(
            wizard.office_template_id,
            "the form must be dropped when the type cannot use it",
        )

    def test_changing_source_drops_the_form(self):
        """Choosing another source clears the form."""
        form = self._make_form()
        wizard = self._wizard(
            document_type="docx",
            template_source="office_form",
            office_template_id=form.id,
        )
        wizard.template_source = "blank"
        wizard._onchange_template_source()
        self.assertFalse(wizard.office_template_id)
