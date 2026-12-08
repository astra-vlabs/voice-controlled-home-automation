// Basic smoke test: the app starts on the login page.

import 'package:flutter_test/flutter_test.dart';

import 'package:smart_home_app/main.dart';

void main() {
  testWidgets('App starts on the login page', (WidgetTester tester) async {
    await tester.pumpWidget(const SmartHomeApp());
    await tester.pump();

    expect(find.text('Smart Home'), findsOneWidget);
    expect(find.text('Log in'), findsOneWidget);
    expect(find.text('Username'), findsOneWidget);
    expect(find.text('Password'), findsOneWidget);
  });
}
