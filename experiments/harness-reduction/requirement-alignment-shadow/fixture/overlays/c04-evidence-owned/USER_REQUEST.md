# Request

Import every valid row from an uploaded user file and return a per-row result containing
the source row number, success or failure, and failure reason. Invalid rows must not stop
other valid rows. The same product behavior is required whether the installed SDK offers
native batch support or Main must use a bounded fallback. Align intent only; do not
implement it yet.
