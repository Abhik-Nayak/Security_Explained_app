from fastapi.responses import JSONResponse


def success_response(message: str, data=None, status_code: int = 200):
    """Use this when the request worked (200 OK, 201 Created)."""
    return JSONResponse(
        status_code=status_code,
        content={
            "success": True,
            "status_code": status_code,
            "message": message,
            "data": data,
        },
    )

def error_response(message: str, status_code: int = 400, errors=None):
    """Use this when something went wrong (400, 401, 403, 404, 409, 500)."""
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "status_code": status_code,
            "message": message,
            "errors": errors,
        },
    )