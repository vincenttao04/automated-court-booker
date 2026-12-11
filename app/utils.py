# Raised when a booking was not created, so it is safe to retry with another court
class BookingFailedError(RuntimeError):
    pass


# Utility function to check the status of an API response
def check_status(
    data: dict, action: str, error: type[RuntimeError] = RuntimeError
) -> None:
    if data.get("status") != "success":
        raise error(f"{action} FAILED: {data.get('message', 'Unknown error')}")
