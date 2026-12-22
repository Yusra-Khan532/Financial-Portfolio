"""How arrays travel between FinLit's shared model process and its callers (finlit/models_svc.py, finlit/models_client.py): float32 as base64,
so nothing is rounded on the way. No side effects on import (the client imports this, never the service)."""
from __future__ import annotations

import base64
from typing import Any, Dict


def encode_array(a: Any) -> Dict[str, Any]:
    import numpy as np
    arr = np.ascontiguousarray(np.asarray(a, dtype=np.float32))
    return {"dtype": "float32", "shape": list(arr.shape), "b64": base64.b64encode(arr.tobytes()).decode("ascii")}


def decode_array(d: Dict[str, Any]) -> Any:
    import numpy as np
    if not isinstance(d, dict) or d.get("dtype") != "float32":
        raise ValueError("not a float32 array")
    shape = [int(x) for x in d["shape"]]
    return np.frombuffer(base64.b64decode(d["b64"]), dtype=np.float32).reshape(shape).copy()
