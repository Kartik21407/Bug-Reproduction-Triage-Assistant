"""Which new passwords are refused at registration, beyond the 8-character
minimum (US-01 criterion 1, NFR-03).

Follows NIST SP 800-63B: no rules about mixing letter cases, digits and
symbols, which push people towards `Password@1`; instead a password that is
one of the most common ones, a repeated or straight run of characters, or
built from the person's own email name is refused, since those are the first
an attacker tries.

`frontend/src/lib/password.ts` repeats these rules so the form can say so
before anything is sent; this module is the one that decides. A change here
is made there too.
"""

# The most common passwords of 8 characters or more, lowercase, taken from
# published lists of leaked passwords, with a few local variants. Shorter
# ones are already refused by the length rule.
COMMON_PASSWORDS = frozenset(
    {
        "12345678", "123456789", "1234567890", "12341234", "12121212", "11223344",
        "123123123", "987654321", "9876543210", "87654321", "147258369", "159753456",
        "741852963", "123654789", "147852369", "11111111", "00000000", "88888888",
        "password", "password1", "password12", "password123", "password@123", "passw0rd",
        "p@ssw0rd", "p@ssword", "pass@123", "qwertyuiop", "qwerty123", "qwerty12",
        "qwerty@123", "1q2w3e4r", "1q2w3e4r5t", "q1w2e3r4", "qwe12345", "1qaz2wsx",
        "zaq12wsx", "12qwaszx", "qazwsxedc", "123qweasd", "qweasdzxc", "asdfghjkl",
        "asdf1234", "asdfasdf", "zxcvbnm1", "abc12345", "abcd1234", "1234abcd",
        "a1b2c3d4", "aa123456", "abcdefgh", "iloveyou", "iloveyou1", "loveyou1",
        "sunshine", "princess", "football", "baseball", "cricket1", "welcome1",
        "welcome123", "welcome@123", "admin123", "admin@123", "administrator", "letmein1",
        "trustno1", "superman", "batman123", "starwars", "whatever", "computer",
        "internet", "michelle", "jennifer", "charlie1", "monkey123", "dragon123",
        "master123", "shadow12", "changeme", "default1", "secret123", "test1234",
        "testtest", "testing123", "hello123", "helloworld", "india123", "india@123",
        "bharat123", "krishna1", "ganesh123", "chocolate", "butterfly", "google123",
        "facebook", "samsung1", "iphone123", "mustang1", "jordan23", "killer123",
        "freedom1", "flower123",
    }
)  # fmt: skip

COMMON_MESSAGE = "This password is too common. Choose one that is harder to guess."
PATTERN_MESSAGE = "This password is too easy to guess. Avoid runs like aaaaaaaa or 12345678."
EMAIL_MESSAGE = "The password must not contain the name part of your email address."

# An email name shorter than this ("ab@...") would refuse too many
# reasonable passwords that happen to contain those letters.
_MIN_EMAIL_NAME = 3


def password_problem(password: str, email: str) -> str | None:
    """What is wrong with `password` as a new password for `email`, in words
    a person can act on, or None when it is acceptable."""
    lowered = password.lower()
    if lowered in COMMON_PASSWORDS:
        return COMMON_MESSAGE

    # The same character throughout (step 0), or straight up or down the
    # alphabet or digits (step 1 or -1), such as aaaaaaaa, lmnopqrs or 98765432.
    steps = {ord(b) - ord(a) for a, b in zip(lowered, lowered[1:], strict=False)}
    if steps in ({0}, {1}, {-1}):
        return PATTERN_MESSAGE

    name = email.lower().split("@")[0]
    if len(name) >= _MIN_EMAIL_NAME and name in lowered:
        return EMAIL_MESSAGE
    return None
