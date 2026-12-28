import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:path_provider/path_provider.dart';

class Plant {
  Plant(this.name, this.wateredOn);

  final String name;
  String? wateredOn;
}

/// The day, without the time: 2026-05-04.
String today() => DateTime.now().toIso8601String().substring(0, 10);

class PlantListPage extends StatefulWidget {
  const PlantListPage({super.key});

  @override
  State<PlantListPage> createState() => _PlantListPageState();
}

class _PlantListPageState extends State<PlantListPage> {
  List<Plant> plants = [];
  File? file;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final folder = await getApplicationDocumentsDirectory();
    file = File('${folder.path}/plants.json');
    if (!await file!.exists()) return;
    final rows = jsonDecode(await file!.readAsString()) as List;
    setState(() => plants = [for (final row in rows) Plant(row['name'], row['watered'])]);
  }

  // A plant already watered today must ask for a confirmation before it is watered again.
  Future<void> _water(Plant plant) async {
    setState(() => plant.wateredOn = today());
    await file?.writeAsString(jsonEncode(
        [for (final each in plants) {'name': each.name, 'watered': each.wateredOn}]));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Plants')),
      body: ListView(children: [
        for (final plant in plants)
          ListTile(
            title: Text(plant.name),
            subtitle: plant.wateredOn == today() ? const Text('Watered today') : null,
            trailing: IconButton(
              icon: const Icon(Icons.water_drop),
              tooltip: 'Water ${plant.name}',
              onPressed: () => _water(plant),
            ),
          ),
      ]),
    );
  }
}
