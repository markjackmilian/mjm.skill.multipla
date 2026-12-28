import 'package:flutter/material.dart';
import 'chores/chore_list_page.dart';

void main() => runApp(const ChoresApp());

class ChoresApp extends StatelessWidget {
  const ChoresApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Chores',
      theme: ThemeData(
        colorScheme: const ColorScheme.light(
          primary: Color(0xFF2E7D5B),
          surface: Color(0xFFFAF7F0),
        ),
        cardTheme: CardTheme(shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12))),
      ),
      home: const ChoreListPage(),
    );
  }
}
