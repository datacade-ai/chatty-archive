
class EmptyResponseError(Exception):
    """Raised when gemini agent returns an empty response"""
    def __init__(self,message:str="Gemini agent returned an empty response"):
        super().__init__(message)
