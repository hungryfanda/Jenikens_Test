// Salted PBKDF2-HMAC-SHA256 password hashes (client-side demo only).
// No plaintext passwords are stored here. Real production apps must verify
// passwords on a backend server over HTTPS using bcrypt, scrypt, or Argon2.
//
// Format per user:
//   username: { salt: '<hex>', iterations: 100000, hash: '<64-char hex>' }
//
// To generate a new entry, see README.md.
window.ALLOWED_USERS = {
  test1: {
    salt: '1b200147092436fc2d578f3cb2755e36',
    iterations: 100000,
    hash: 'c0140515ff1769350b1e2e8e63998fb97cb1a381e3cde3344e50f7abcb5ec7e6'
  },
  test2: {
    salt: '34d03cbf676a80587061178002e7fd99',
    iterations: 100000,
    hash: '47e0f4ee80f6b20f6c204c7d80bfdd8bdfc072aacf79ed0a490d1411d2dbbd22'
  },
  test3: {
    salt: '91ccc30ea155bc54328af5bec43297a5',
    iterations: 100000,
    hash: 'af05723554f635e0bd5e7b2905b95b5fad492b60a141d2fe7c11f236abba6416'
  }
};
