class AdAgentError(Exception):
    """관리자에게 그대로 보여 줘도 되는 오류 (한국어 문장 + HTTP 상태)."""

    def __init__(self, message, status):
        super().__init__(message)
        self.message = message
        self.status = status
