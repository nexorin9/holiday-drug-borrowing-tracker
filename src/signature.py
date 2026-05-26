"""
签名验证模块
支持 Base64 签名字段验证、格式校验、数字签名扩展接口
"""
import base64
import hashlib
import hmac
from typing import Optional, Tuple


def base64_decode(signature_base64: str) -> bytes:
    """
    解码 Base64 签名字符串

    Args:
        signature_base64: Base64 编码的签名字符串

    Returns:
        解码后的二进制数据

    Raises:
        ValueError: 当签名格式无效时
    """
    if not signature_base64:
        raise ValueError("签名字段为空")

    try:
        # 去除可能的空白字符
        sig = signature_base64.strip()
        return base64.b64decode(sig)
    except Exception as e:
        raise ValueError(f"签名 Base64 解码失败: {e}")


def validate_format(signature_base64: Optional[str]) -> Tuple[bool, str]:
    """
    验证签名字段格式是否有效

    Args:
        signature_base64: 待验证的签名字符串

    Returns:
        (是否有效, 错误信息)
    """
    if not signature_base64:
        return False, "签名字段为空"

    if not isinstance(signature_base64, str):
        return False, "签名字段必须是字符串"

    # 去除空白后检查长度
    sig = signature_base64.strip()
    if len(sig) < 4:
        return False, "签名字段长度不足"

    # 检查是否为有效 Base64
    try:
        base64.b64decode(sig)
        return True, ""
    except Exception as e:
        return False, f"无效的 Base64 格式: {e}"


def sign_data(data: str, private_key: Optional[str] = None) -> str:
    """
    生成数据签名（HMAC-SHA256）

    Args:
        data: 待签名的数据字符串
        private_key: 私钥（可选，用于 HMAC）

    Returns:
        Base64 编码的签名字符串

    Note:
        此为简易签名实现，供测试和演示用。
        生产环境应使用 RSA 数字签名（参见 sign_data_rsa）。
    """
    if private_key:
        signature = hmac.new(
            private_key.encode("utf-8"),
            data.encode("utf-8"),
            hashlib.sha256
        ).digest()
    else:
        # 无私钥时使用数据本身的哈希（仅用于演示）
        signature = hashlib.sha256(data.encode("utf-8")).digest()

    return base64.b64encode(signature).decode("utf-8")


def verify_signature(data: str, signature: str, private_key: Optional[str] = None) -> bool:
    """
    验证数据签名

    Args:
        data: 原始数据字符串
        signature: Base64 编码的签名字符串
        private_key: 私钥（可选）

    Returns:
        签名是否有效
    """
    try:
        expected = sign_data(data, private_key)
        return hmac.compare_digest(expected, signature)
    except Exception:
        return False


def sign_data_rsa(data: str, private_key_path: str) -> str:
    """
    使用 RSA 私钥生成数字签名（预留扩展接口）

    Args:
        data: 待签名的数据字符串
        private_key_path: RSA 私钥文件路径

    Returns:
        Base64 编码的签名字符串

    Raises:
        NotImplementedError: 此功能需要 pycryptodome 库
    """
    try:
        from Crypto.Signature import pkcs1_15
        from Crypto.Hash import SHA256
        from Crypto.PublicKey import RSA

        with open(private_key_path, "rb") as f:
            key = RSA.import_key(f.read())

        h = SHA256.new(data.encode("utf-8"))
        signature = pkcs1_15.new(key).sign(h)

        return base64.b64encode(signature).decode("utf-8")
    except ImportError:
        raise NotImplementedError(
            "RSA 签名需要 pycryptodome 库。"
            "请运行: pip install pycryptodome"
        )


def verify_signature_rsa(data: str, signature: str, public_key_path: str) -> bool:
    """
    验证 RSA 数字签名（预留扩展接口）

    Args:
        data: 原始数据字符串
        signature: Base64 编码的签名字符串
        public_key_path: RSA 公钥文件路径

    Returns:
        签名是否有效

    Raises:
        NotImplementedError: 此功能需要 pycryptodome 库
    """
    try:
        from Crypto.Signature import pkcs1_15
        from Crypto.Hash import SHA256
        from Crypto.PublicKey import RSA

        with open(public_key_path, "rb") as f:
            key = RSA.import_key(f.read())

        h = SHA256.new(data.encode("utf-8"))
        sig_bytes = base64.b64decode(signature)

        try:
            pkcs1_15.new(key).verify(h, sig_bytes)
            return True
        except Exception:
            return False
    except ImportError:
        raise NotImplementedError(
            "RSA 签名验证需要 pycryptodome 库。"
            "请运行: pip install pycryptodome"
        )