/// Domain Entity: AuthUser
///
/// Merepresentasikan data user yang sedang login. Terpisah dari
/// AuthTokens karena keduanya punya siklus hidup berbeda -- token bisa
/// di-refresh tanpa mengubah data user, dan sebaliknya.
class AuthUser {
  final String id;
  final String email;
  final String fullName;

  const AuthUser({
    required this.id,
    required this.email,
    required this.fullName,
  });

  factory AuthUser.fromJson(Map<String, dynamic> json) {
    return AuthUser(
      id: json['user_id'] as String,
      email: json['email'] as String,
      fullName: json['full_name'] as String,
    );
  }

  Map<String, dynamic> toStorageJson() {
    return {'user_id': id, 'email': email, 'full_name': fullName};
  }
}
