from collections import OrderedDict
from threading import RLock
from uuid import uuid4


class AnalysisSessionStore:

    def __init__(self, max_sessions=2):

        if max_sessions < 1:
            raise ValueError("max_sessions must be positive")

        self.max_sessions = max_sessions
        self._sessions = OrderedDict()
        self._lock = RLock()

    def add(self, result, dataset_name, is_demo):

        analysis_id = str(uuid4())

        session = {
            "result": result,
            "dataset_name": dataset_name,
            "is_demo": is_demo,
        }

        with self._lock:

            self._sessions[analysis_id] = session

            while len(self._sessions) > self.max_sessions:
                self._sessions.popitem(last=False)

        return analysis_id

    def get(self, analysis_id):

        with self._lock:

            session = self._sessions.get(analysis_id)

            if session is None:
                raise KeyError(analysis_id)

            self._sessions.move_to_end(analysis_id)

            return session

    def clear(self):

        with self._lock:
            self._sessions.clear()


sessions = AnalysisSessionStore(max_sessions=2)
