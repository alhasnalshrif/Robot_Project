"""Robot navigation and local management APIs."""

from __future__ import annotations

from flask import Blueprint, jsonify, request, session

from ..repositories.robot_repository import RobotRepository


def create_robot_blueprint(repository: RobotRepository, manager, transport, logger) -> Blueprint:
    robot = Blueprint('robot', __name__)

    def execute_tool(tool_name, arguments, requested_by=None):
        """Execute one validated, local robot command."""
        if tool_name == 'move_robot':
            location_id = arguments.get('location_id')
            if not isinstance(location_id, int):
                return {'status': 'error', 'message': 'location_id must be an integer.'}, 400
            location = repository.get_location(location_id)
            if not location:
                return {'status': 'error', 'message': 'Location not found.'}, 404
            started, task_or_error = manager.start_move(location_id, location['desc'], requested_by)
        elif tool_name == 'return_robot':
            started, task_or_error = manager.start_return(requested_by)
        elif tool_name == 'stop_robot':
            manager.cancel()
            return {'status': 'success', 'message': 'Robot task cancelled.'}, 200
        else:
            return {'status': 'error', 'message': 'Unsupported robot tool.'}, 400
        if not started:
            return {'status': 'error', 'message': task_or_error}, 409
        return {'status': 'success', 'message': 'Robot task started.', 'task_id': task_or_error}, 202

    @robot.route('/go-to-location/<int:room_id>', methods=['POST'])
    def go_to_location(room_id: int):
        location = repository.get_location(room_id)
        if not location:
            return jsonify({'status': 'error', 'message': 'Location not found.'}), 404
        started, task_or_error = manager.start_move(room_id, location['desc'], session.get('user_code'))
        if not started:
            return jsonify({'status': 'error', 'message': task_or_error}), 409
        return jsonify({'status': 'success', 'message': 'Robot started moving...', 'task_id': task_or_error}), 202

    @robot.route('/api/execute-robot-tool', methods=['POST'])
    def execute_robot_tool_api():
        data = request.get_json(silent=True) or {}
        payload, status = execute_tool(data.get('tool'), data.get('arguments', {}), session.get('user_code'))
        return jsonify(payload), status

    @robot.route('/get-locations-list')
    def get_locations_list():
        return jsonify(repository.list_locations())

    @robot.route('/add-location', methods=['POST'])
    def add_location():
        data = request.get_json(silent=True) or {}
        name, description = data.get('name', '').strip(), data.get('desc', '').strip()
        if not name or not description:
            return jsonify({'status': 'error', 'message': 'Name and description are required.'}), 400
        location_id = repository.create_location(name, description, data.get('password', ''))
        return jsonify({'status': 'success', 'id': location_id})

    @robot.route('/update-location', methods=['POST'])
    def update_location():
        data = request.get_json(silent=True) or {}
        if not data.get('id') or not data.get('name', '').strip() or not data.get('desc', '').strip():
            return jsonify({'status': 'error', 'message': 'Location id, name and description are required.'}), 400
        if not repository.update_location(int(data['id']), data['name'].strip(), data['desc'].strip()):
            return jsonify({'status': 'error', 'message': 'Location not found.'}), 404
        return jsonify({'status': 'success'})

    @robot.route('/delete-location/<int:loc_id>', methods=['DELETE'])
    def delete_location(loc_id: int):
        if not repository.delete_location(loc_id):
            return jsonify({'status': 'error', 'message': 'Location not found.'}), 404
        return jsonify({'status': 'success'})

    @robot.route('/set-voice-speed', methods=['POST'])
    def set_voice_speed():
        data = request.get_json(silent=True) or {}
        try:
            speed = int(data.get('speed', 150))
        except (TypeError, ValueError):
            return jsonify({'status': 'error', 'message': 'Speed must be a number.'}), 400
        speed = max(80, min(speed, 250))
        repository.set_voice_speed(speed)
        return jsonify({'status': 'success', 'speed': speed})

    def status_payload():
        try:
            connected = bool(transport.simulate or (getattr(transport, 'connection', None) and transport.connection.is_open))
        except Exception:
            connected = False
        return {'connected': connected, **manager.status()}

    @robot.route('/api/connection-status')
    def connection_status():
        """Compatibility endpoint used by the existing navigation UI."""
        return jsonify(status_payload())

    @robot.route('/api/robot/status')
    def robot_status():
        """Canonical robot state endpoint for future dashboards or clients."""
        return jsonify(status_payload())

    @robot.route('/api/robot-logs')
    def robot_logs():
        return jsonify(repository.recent_robot_logs())

    @robot.route('/api/reconnect-esp', methods=['POST'])
    def reconnect_esp():
        try:
            success = transport.connect()
        except Exception:
            logger.exception('ESP32 reconnect failed')
            success = False
        return jsonify({'success': success})

    @robot.route('/api/reset-busy', methods=['POST'])
    def reset_busy():
        manager.cancel()
        logger.warning('Robot task cancelled by %s', session.get('user_code'))
        return jsonify({'success': True})

    return robot
