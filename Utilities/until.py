import json
import os
from google.protobuf.message import Message
from google.protobuf import json_format, message
from Crypto.Cipher import AES
from Configuration.AESConfiguration import MAIN_KEY, MAIN_IV

# Resolve the project root based on this file's location (works in Vercel serverless too)
_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def load_accounts():
    """
    Load account credentials from AccountConfiguration.json using an absolute path.
    Returns an empty dict (instead of crashing) if the file is missing, so the
    server can still start on Vercel — individual API requests will return a clear
    NO_ACCOUNTS error rather than the whole function failing to boot.
    """
    config_path = os.path.join(_BASE_DIR, 'Configuration', 'AccountConfiguration.json')
    try:
        with open(config_path, 'r') as file:
            return json.load(file)
    except FileNotFoundError:
        print(f"[WARNING] AccountConfiguration.json not found at: {config_path}")
        return {}
    except json.JSONDecodeError as e:
        print(f"[WARNING] Error parsing AccountConfiguration.json: {e}")
        return {}


def pad(text: bytes) -> bytes:
    padding_length = AES.block_size - (len(text) % AES.block_size)
    return text + bytes([padding_length] * padding_length)


def unpad(data: bytes) -> bytes:
    if not data:
        raise ValueError("Empty data, cannot unpad")
    padding_length = data[-1]
    if padding_length == 0 or padding_length > AES.block_size:
        raise ValueError(f"Invalid padding length: {padding_length}")
    return data[:-padding_length]


def aes_cbc_encrypt(text: bytes) -> bytes:
    aes = AES.new(MAIN_KEY, AES.MODE_CBC, MAIN_IV)
    return aes.encrypt(pad(text))


def aes_cbc_decrypt(data: bytes) -> bytes:
    aes = AES.new(MAIN_KEY, AES.MODE_CBC, MAIN_IV)
    decrypted = aes.decrypt(data)
    return unpad(decrypted)


def encode_protobuf(data: dict, proto_message: Message) -> bytes:
    """Convert dictionary to AES-encrypted protobuf bytes."""
    if not isinstance(data, dict):
        raise ValueError("Data must be a dictionary")
    if not isinstance(proto_message, Message):
        raise ValueError("proto_message must be a protobuf Message")
    try:
        json_format.ParseDict(data, proto_message)
        return aes_cbc_encrypt(proto_message.SerializeToString())
    except Exception as e:
        raise Exception(f"Proto conversion failed: {str(e)}")


def decode_protobuf(encoded_data: bytes, message_type) -> dict:
    """
    Decode protobuf response data.
    Tries AES decryption first, falls back to raw protobuf parsing.
    """
    try:
        decrypted = aes_cbc_decrypt(encoded_data)
        instance = message_type()
        instance.ParseFromString(decrypted)
        result = json.loads(json_format.MessageToJson(instance, preserving_proto_field_name=True))
        if result:
            return result
    except Exception:
        pass

    try:
        instance = message_type()
        instance.ParseFromString(encoded_data)
        return json.loads(json_format.MessageToJson(instance, preserving_proto_field_name=True))
    except Exception as e:
        raise Exception(f"Failed to decode protobuf (tried both encrypted and raw): {str(e)}")
