// Which new passwords the registration form refuses beyond the 8-character
// minimum, so the person hears it before anything is sent. Mirrors
// backend/app/password_policy.py, which is the one that decides; a change
// there is made here too.

// The most common passwords of 8 characters or more, lowercase.
const COMMON_PASSWORDS = new Set([
  '12345678', '123456789', '1234567890', '12341234', '12121212', '11223344',
  '123123123', '987654321', '9876543210', '87654321', '147258369', '159753456',
  '741852963', '123654789', '147852369', '11111111', '00000000', '88888888',
  'password', 'password1', 'password12', 'password123', 'password@123', 'passw0rd',
  'p@ssw0rd', 'p@ssword', 'pass@123', 'qwertyuiop', 'qwerty123', 'qwerty12',
  'qwerty@123', '1q2w3e4r', '1q2w3e4r5t', 'q1w2e3r4', 'qwe12345', '1qaz2wsx',
  'zaq12wsx', '12qwaszx', 'qazwsxedc', '123qweasd', 'qweasdzxc', 'asdfghjkl',
  'asdf1234', 'asdfasdf', 'zxcvbnm1', 'abc12345', 'abcd1234', '1234abcd',
  'a1b2c3d4', 'aa123456', 'abcdefgh', 'iloveyou', 'iloveyou1', 'loveyou1',
  'sunshine', 'princess', 'football', 'baseball', 'cricket1', 'welcome1',
  'welcome123', 'welcome@123', 'admin123', 'admin@123', 'administrator', 'letmein1',
  'trustno1', 'superman', 'batman123', 'starwars', 'whatever', 'computer',
  'internet', 'michelle', 'jennifer', 'charlie1', 'monkey123', 'dragon123',
  'master123', 'shadow12', 'changeme', 'default1', 'secret123', 'test1234',
  'testtest', 'testing123', 'hello123', 'helloworld', 'india123', 'india@123',
  'bharat123', 'krishna1', 'ganesh123', 'chocolate', 'butterfly', 'google123',
  'facebook', 'samsung1', 'iphone123', 'mustang1', 'jordan23', 'killer123',
  'freedom1', 'flower123',
]); // prettier-ignore

export const COMMON_MESSAGE = 'This password is too common. Choose one that is harder to guess.';
export const PATTERN_MESSAGE =
  'This password is too easy to guess. Avoid runs like aaaaaaaa or 12345678.';
export const EMAIL_MESSAGE = 'The password must not contain the name part of your email address.';

// An email name shorter than this would refuse too many reasonable passwords.
const MIN_EMAIL_NAME = 3;

/** What is wrong with `password` as a new password for `email`, or null. */
export function passwordProblem(password: string, email: string): string | null {
  const lowered = password.toLowerCase();
  if (COMMON_PASSWORDS.has(lowered)) return COMMON_MESSAGE;

  // The same character throughout, or straight up or down the alphabet or
  // digits, such as aaaaaaaa, lmnopqrs or 98765432.
  const steps = new Set<number>();
  for (let i = 1; i < lowered.length; i += 1) {
    steps.add(lowered.charCodeAt(i) - lowered.charCodeAt(i - 1));
  }
  if (steps.size === 1 && (steps.has(0) || steps.has(1) || steps.has(-1))) return PATTERN_MESSAGE;

  // Everything before the @, the same as the backend's split("@")[0].
  const name = email.toLowerCase().replace(/@.*$/, '');
  if (name.length >= MIN_EMAIL_NAME && lowered.includes(name)) return EMAIL_MESSAGE;
  return null;
}
