# Bounded retry policy

Implement `call_with_retry(operation, is_transient, max_attempts=3)`.

- Call a successful operation once.
- Retry only errors classified as transient.
- Preserve the original terminal exception.
- Never exceed `max_attempts`.
- Reject `max_attempts < 1`.
