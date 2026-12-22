"""비밀번호 규칙: 8자 이상, 문자로만 X, 숫자로만 X

settings.AUTH_PASSWORD_VALIDATORS 에 등록해서 회원가입·비밀번호 변경·비밀번호 재설정·
비밀번호 미리 검사(POST /api/accounts/check/password/)가 모두 같은 규칙을 쓴다.
"""

from django.core.exceptions import ValidationError

MIN_PASSWORD_LENGTH = 8


class MinimumLengthValidator:
    def __init__(self, min_length=MIN_PASSWORD_LENGTH):
        self.min_length = min_length

    def validate(self, password, user=None):
        if len(password) < self.min_length:
            raise ValidationError(f'비밀번호는 {self.min_length}자 이상으로 입력해 주세요.',
                                  code='password_too_short')

    def get_help_text(self):
        return f'비밀번호는 {self.min_length}자 이상이어야 해요.'


class NotOnlyLettersValidator:
    """영문·한글 등 문자로만 된 비밀번호를 막는다. (숫자나 특수문자를 하나 이상 섞어야 함)"""

    def validate(self, password, user=None):
        if password.isalpha():
            raise ValidationError('문자로만 된 비밀번호는 쓸 수 없어요. 숫자나 특수문자를 섞어 주세요.',
                                  code='password_entirely_letters')

    def get_help_text(self):
        return '문자로만 된 비밀번호는 쓸 수 없어요.'


class NotOnlyDigitsValidator:
    def validate(self, password, user=None):
        if password.isdigit():
            raise ValidationError('숫자로만 된 비밀번호는 쓸 수 없어요. 문자를 섞어 주세요.',
                                  code='password_entirely_numeric')

    def get_help_text(self):
        return '숫자로만 된 비밀번호는 쓸 수 없어요.'
