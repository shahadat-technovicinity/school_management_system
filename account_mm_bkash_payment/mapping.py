"""বিকাশের ডকুমেন্ট পেলে শুধু এই ফাইল বদলান (ফিল্ডের নাম ও কোড)।"""
# বিকাশ থেকে আসা request এর ফিল্ড
IN_REF = 'billerRef'        # Student ID বা Application ID
IN_TRX = 'trxID'
IN_AMOUNT = 'amount'
IN_TIME = 'paymentTime'

# আমাদের response এর ফিল্ড
OUT_STATUS = 'status'
OUT_CODE = 'code'
OUT_MESSAGE = 'message'
OUT_REF = 'billerRef'
OUT_NAME = 'name'
OUT_CLASS = 'class'
OUT_DESC = 'description'
OUT_AMOUNT = 'amount'
OUT_TRX = 'trxID'

SUCCESS = 'success'
FAILED = 'failed'

APPLICATION_PREFIX = 'APP'

CODES = {
    'OK': '0000',
    'BAD_REQUEST': '1001',
    'UNAUTHORIZED': '1002',
    'NOT_FOUND': '1003',
    'NO_DUE': '1004',
    'AMOUNT_MISMATCH': '1005',
    'NOT_ELIGIBLE': '1006',
    'DUPLICATE_TRX': '1007',
    'TRX_NOT_FOUND': '1008',
    'SERVER_ERROR': '1099',
}