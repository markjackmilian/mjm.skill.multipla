import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../shared/date_label.dart';
import 'chore.dart';
import 'chore_form_page.dart';

class ChoreListPage extends StatefulWidget {
  const ChoreListPage({super.key});

  @override
  State<ChoreListPage> createState() => _ChoreListPageState();
}

class _ChoreListPageState extends State<ChoreListPage> {
  List<Chore> chores = [];

  Future<void> _add() async {
    final limits = jsonDecode(await rootBundle.loadString('assets/config/limits.json'));
    if (chores.where((chore) => !chore.isDone).length >= limits['maxOpenChores']) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(limits['limitMessage'])));
      return;
    }
    final chore = await Navigator.push<Chore>(
        context, MaterialPageRoute(builder: (_) => const ChoreFormPage()));
    if (chore != null) setState(() => chores.add(chore));
  }

  void _done(Chore chore) {
    final today = DateTime.now();
    setState(() {
      chores.remove(chore);
      chores.add(Chore(name: chore.name, due: chore.due, doneOn: today));
      final next = chore.next(today);
      if (next != null) chores.add(next);
    });
  }

  @override
  Widget build(BuildContext context) {
    final open = chores.where((chore) => !chore.isDone).toList()
      ..sort((a, b) => a.due.compareTo(b.due));
    return Scaffold(
      appBar: AppBar(title: const Text('Chores')),
      body: open.isEmpty
          ? const Center(child: Text('Nothing to do. Sit down.'))
          : ListView(children: [
              for (final chore in open)
                Card(
                  child: ListTile(
                    title: Text(chore.name),
                    subtitle: Text(dateLabel(chore.due, DateTime.now())),
                    trailing: IconButton(
                      icon: const Icon(Icons.check),
                      tooltip: 'Mark ${chore.name} as done',
                      onPressed: () => _done(chore),
                    ),
                  ),
                ),
            ]),
      floatingActionButton: FloatingActionButton(onPressed: _add, child: const Icon(Icons.add)),
    );
  }
}
