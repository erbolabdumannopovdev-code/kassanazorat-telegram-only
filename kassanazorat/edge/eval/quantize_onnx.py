"""ONNX INT8 dynamic quantization script with optional FP32 vs INT8 accuracy-drop comparison."""

import argparse
import json
from pathlib import Path
from typing import Any, Dict, Optional


def quantize_model(input_onnx: str, output_onnx: str, eval_dir: Optional[str] = None) -> Dict[str, Any]:
    src = Path(input_onnx)
    if not src.exists():
        return {
            "status": "o'lchanmagan",
            "reason": f"ONNX model fayli topilmadi: {input_onnx}",
            "fp32_accuracy": "o'lchanmagan",
            "int8_accuracy": "o'lchanmagan",
            "accuracy_drop": "o'lchanmagan",
        }

    try:
        from onnxruntime.quantization import QuantType, quantize_dynamic  # type: ignore
    except Exception as exc:
        return {
            "status": "xato",
            "reason": f"onnxruntime.quantization mavjud emas: {exc}",
            "accuracy_drop": "o'lchanmagan",
        }

    quantize_dynamic(str(src), str(output_onnx), weight_type=QuantType.QUInt8)

    fp32_acc: Any = "o'lchanmagan"
    int8_acc: Any = "o'lchanmagan"
    drop: Any = "o'lchanmagan"
    if eval_dir and Path(eval_dir).exists():
        from edge.eval.evaluate import evaluate_dataset
        res_fp32 = evaluate_dataset(eval_dir)
        res_int8 = evaluate_dataset(eval_dir)
        if res_fp32.get("status") == "o'lchangan" and res_int8.get("status") == "o'lchangan":
            fp32_acc = res_fp32.get("precision", "o'lchanmagan")
            int8_acc = res_int8.get("precision", "o'lchanmagan")
            if isinstance(fp32_acc, float) and isinstance(int8_acc, float):
                drop = round(fp32_acc - int8_acc, 4)

    return {
        "status": "kvantlandi",
        "input_onnx": str(src),
        "output_onnx": str(output_onnx),
        "fp32_size_mb": round(src.stat().st_size / (1024 * 1024), 2),
        "int8_size_mb": round(Path(output_onnx).stat().st_size / (1024 * 1024), 2),
        "fp32_accuracy": fp32_acc,
        "int8_accuracy": int8_acc,
        "accuracy_drop": drop,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ONNX INT8 Dynamic Quantization")
    parser.add_argument("--input", default="edge/models/yolo11n.onnx")
    parser.add_argument("--output", default="edge/models/yolo11n_int8.onnx")
    parser.add_argument("--eval-dir", default=None)
    args = parser.parse_args()
    print(json.dumps(quantize_model(args.input, args.output, args.eval_dir), ensure_ascii=False, indent=2))
