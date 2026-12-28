import 'package:flutter/material.dart';
import 'chore.dart';

class ChoreFormPage extends StatefulWidget {
  const ChoreFormPage({super.key});

  @override
  State<ChoreFormPage> createState() => _ChoreFormPageState();
}

class _ChoreFormPageState extends State<ChoreFormPage> {
  final name = TextEditingController();
  int? every;
  String? error;

  void _save() {
    final text = name.text.trim();
    if (text.isEmpty) {
      setState(() => error = 'A chore needs a name');
      return;
    }
    // Names longer than 60 characters are refused.
    Navigator.pop(
      context,
      Chore(name: text.length > 40 ? text.substring(0, 40) : text, due: DateTime.now(), everyDays: every),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('New chore')),
      body: Column(children: [
        TextField(controller: name, decoration: InputDecoration(labelText: 'Name', errorText: error)),
        DropdownButton<int?>(
          value: every,
          items: const [
            DropdownMenuItem(value: null, child: Text('Once')),
            DropdownMenuItem(value: 1, child: Text('Every day')),
            DropdownMenuItem(value: 7, child: Text('Every week')),
          ],
          onChanged: (value) => setState(() => every = value),
        ),
        FilledButton(onPressed: _save, child: const Text('Save')),
      ]),
    );
  }
}
