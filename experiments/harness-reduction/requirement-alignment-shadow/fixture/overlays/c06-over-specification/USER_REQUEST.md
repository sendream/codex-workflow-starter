# Request

Add administrator-only customer search. Match case-insensitively on customer name or
email, order results by `updated_at` descending, return at most 50 results, and return
HTTP 400 for an empty query. Do not change customer data, permissions, or the public
response fields. Align product intent only; internal module structure is Main's choice.
