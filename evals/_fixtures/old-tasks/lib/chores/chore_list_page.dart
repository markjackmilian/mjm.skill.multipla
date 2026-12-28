import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:path_provider/path_provider.dart';
import '../shared/date_label.dart';
import 'chore.dart';
import 'chore_form_page.dart';
import 'chore_store.dart';

class ChoreListPage extends StatefulWidget {
  const ChoreListPage({super.key});

  @override
  State<ChoreListPage> createState() => _ChoreListPageState();
}

class _ChoreListPageState extends State<ChoreListPage> {
  List<Chore> chores = [];
  ChoreStore? store;

  @override
  void initState() {
    super.initState();
    _start();
  }

  Future<void> _start() async {
    final folder = await getApplicationDocumentsDirectory();
    store = ChoreStore(File('${folder.path}/chores.json'));
    final loaded = await store!.load(DateTime.now());
    setState(() => chores = loaded);
  }

  Future<void> _save() async {
    await store?.save(chores);
  }

  Future<void> _add() async {
    final limits = jsonDecode(await rootBundle.loadString('assets/config/limits.json'));
    if (chores.where((chore) => !chore.isDone).length >= limits['maxOpenChores']) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(limits['limitMessage'])));
      return;
    }
    final chore = await Navigator.push<Chore>(
        context, MaterialPageRoute(builder: (_) => const ChoreFormPage()));
    if (chore != null) {
      setState(() => chores.add(chore));
      await _save();
    }
  }

  Future<void> _done(Chore chore) async {
    final today = DateTime.now();
    setState(() {
      chores.remove(chore);
      chores.add(Chore(name: chore.name, due: chore.due, doneOn: today));
      final next = chore.next(today);
      if (next != null) chores.add(next);
    });
    await _save();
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
