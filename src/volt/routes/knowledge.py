"""Admin-only APIs for importing and inspecting local RAG documents."""

from __future__ import annotations

from pathlib import Path

from flask import Blueprint, jsonify, request, session
from werkzeug.utils import secure_filename

from ..knowledge.service import extract_text


def create_knowledge_blueprint(store, upload_dir: Path, event_bus) -> Blueprint:
    knowledge = Blueprint('knowledge', __name__)
    upload_dir.mkdir(parents=True, exist_ok=True)

    def admin_only():
        return session.get('user_role') == 'admin'

    @knowledge.route('/api/knowledge/documents')
    def documents():
        if not admin_only():
            return jsonify({'message': 'Admin access required.'}), 403
        return jsonify(store.documents())

    @knowledge.route('/api/knowledge/search')
    def search():
        query = request.args.get('q', '').strip()
        return jsonify(store.search(query) if query else [])

    @knowledge.route('/api/knowledge/import', methods=['POST'])
    def import_document():
        if not admin_only():
            return jsonify({'message': 'Admin access required.'}), 403
        upload = request.files.get('file')
        if not upload or not upload.filename:
            return jsonify({'message': 'Document file is required.'}), 400
        filename = secure_filename(upload.filename)
        if Path(filename).suffix.lower() not in {'.pdf', '.docx', '.txt', '.md'}:
            return jsonify({'message': 'Supported formats: PDF, DOCX, TXT, MD.'}), 400
        path = upload_dir / filename
        upload.save(path)
        try:
            text = extract_text(str(path)).strip()
            if not text:
                raise ValueError('No readable text found in document.')
            chunks = store.replace_document(filename, Path(filename).suffix.lower(), text)
        except Exception as error:
            path.unlink(missing_ok=True)
            return jsonify({'message': str(error)}), 400
        event_bus.publish('knowledge.imported', filename=filename, chunks=chunks)
        return jsonify({'ok': True, 'filename': filename, 'chunks': chunks}), 201

    return knowledge
