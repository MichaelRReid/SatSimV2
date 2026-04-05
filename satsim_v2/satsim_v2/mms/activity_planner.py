"""Activity Planner - generates activity timelines from mission requests."""


class ActivityPlanner:
    def __init__(self):
        self._activities = []
        self._planning_horizon_hours = 24

    def plan_activity(self, activity: dict) -> bool:
        self._activities.append(activity)
        self._activities.sort(key=lambda a: a.get('start_met_s', 0))
        return True

    def get_timeline(self) -> list:
        return self._activities.copy()

    def clear(self):
        self._activities.clear()

    def generate_command_sequence(self) -> list:
        commands = []
        for act in self._activities:
            commands.append({'delay_s': act.get('start_met_s', 0), 'command': act})
        return commands
