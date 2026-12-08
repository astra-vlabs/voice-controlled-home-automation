import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:speech_to_text/speech_to_text.dart';

// Default login credentials (changeable in Settings, stored in prefs).
const String kDefaultUser = 'admin';
const String kDefaultPass = 'admin';

void main() => runApp(const SmartHomeApp());

class SmartHomeApp extends StatelessWidget {
  const SmartHomeApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Smart Home',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorSchemeSeed: Colors.teal,
        useMaterial3: true,
        brightness: Brightness.dark,
      ),
      home: const LoginPage(),
    );
  }
}

class LoginPage extends StatefulWidget {
  const LoginPage({super.key});

  @override
  State<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends State<LoginPage> {
  final _user = TextEditingController();
  final _pass = TextEditingController();
  String? _error;
  bool _busy = false;

  Future<void> _login() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    final prefs = await SharedPreferences.getInstance();
    final u = prefs.getString('authUser') ?? kDefaultUser;
    final p = prefs.getString('authPass') ?? kDefaultPass;
    if (_user.text.trim() == u && _pass.text == p) {
      if (!mounted) return;
      Navigator.of(context).pushReplacement(
        MaterialPageRoute(builder: (_) => const HomePage()),
      );
    } else {
      setState(() {
        _error = 'Invalid username or password';
        _busy = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(28),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Image.asset('assets/logo.png', height: 120,
                  errorBuilder: (_, __, ___) =>
                      const Icon(Icons.home, size: 100, color: Colors.teal)),
              const SizedBox(height: 16),
              const Text('Smart Home',
                  style: TextStyle(fontSize: 26, fontWeight: FontWeight.bold)),
              const SizedBox(height: 28),
              TextField(
                controller: _user,
                autocorrect: false,
                enableSuggestions: false,
                decoration: const InputDecoration(
                  labelText: 'Username',
                  prefixIcon: Icon(Icons.person),
                  border: OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 16),
              TextField(
                controller: _pass,
                obscureText: true,
                onSubmitted: (_) => _login(),
                decoration: const InputDecoration(
                  labelText: 'Password',
                  prefixIcon: Icon(Icons.lock),
                  border: OutlineInputBorder(),
                ),
              ),
              if (_error != null) ...[
                const SizedBox(height: 12),
                Text(_error!, style: const TextStyle(color: Colors.redAccent)),
              ],
              const SizedBox(height: 24),
              SizedBox(
                width: double.infinity,
                child: FilledButton(
                  onPressed: _busy ? null : _login,
                  style: FilledButton.styleFrom(
                    padding: const EdgeInsets.symmetric(vertical: 16),
                  ),
                  child: _busy
                      ? const SizedBox(
                          height: 20,
                          width: 20,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Text('Log in'),
                ),
              ),
              const SizedBox(height: 16),
              Text('Default: $kDefaultUser / $kDefaultPass',
                  style: const TextStyle(color: Colors.white38, fontSize: 12)),
            ],
          ),
        ),
      ),
    );
  }

  @override
  void dispose() {
    _user.dispose();
    _pass.dispose();
    super.dispose();
  }
}

class HomePage extends StatefulWidget {
  const HomePage({super.key});

  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> with SingleTickerProviderStateMixin {
  // Default points at the Android emulator's host alias. On a real phone,
  // change this to your PC's LAN IP, e.g. http://192.168.1.50:5000
  String _serverUrl = 'http://10.0.2.2:5000';
  bool _online = false;
  String _status = 'Not connected';

  // Login credentials (changeable in Settings).
  String _username = kDefaultUser;
  String _password = kDefaultPass;

  final SpeechToText _speech = SpeechToText();
  bool _speechReady = false;
  bool _listening = false;
  String _heard = '';

  late final TabController _tabs = TabController(length: 2, vsync: this);

  @override
  void initState() {
    super.initState();
    _loadPrefs();
    _initSpeech();
  }

  Future<void> _loadPrefs() async {
    final prefs = await SharedPreferences.getInstance();
    setState(() {
      _serverUrl = prefs.getString('serverUrl') ?? _serverUrl;
      _username = prefs.getString('authUser') ?? kDefaultUser;
      _password = prefs.getString('authPass') ?? kDefaultPass;
    });
    _checkHealth();
  }

  Future<void> _saveCreds(String user, String pass) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('authUser', user);
    await prefs.setString('authPass', pass);
    setState(() {
      _username = user;
      _password = pass;
    });
  }

  Future<void> _saveUrl(String url) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('serverUrl', url);
    setState(() => _serverUrl = url);
    _checkHealth();
  }

  Future<void> _initSpeech() async {
    final ok = await _speech.initialize(
      onError: (e) => _setStatus('Speech error: ${e.errorMsg}'),
      onStatus: (s) {
        if (s == 'done' || s == 'notListening') {
          if (mounted) setState(() => _listening = false);
        }
      },
    );
    setState(() => _speechReady = ok);
  }

  void _setStatus(String s) {
    if (mounted) setState(() => _status = s);
  }

  // ---- Networking ----------------------------------------------------------
  Future<void> _checkHealth() async {
    try {
      final r = await http
          .get(Uri.parse('$_serverUrl/health'))
          .timeout(const Duration(seconds: 4));
      final body = jsonDecode(r.body);
      setState(() {
        _online = r.statusCode == 200 && body['ok'] == true;
        final port =
            body['port'] ?? (body['simulate'] == true ? 'SIMULATE' : 'no Arduino');
        _status = _online ? 'Connected ($port)' : 'Server error';
      });
    } catch (_) {
      setState(() {
        _online = false;
        _status = 'Cannot reach server';
      });
    }
  }

  Future<void> _send({String? command, String? text}) async {
    _setStatus('Sending...');
    try {
      final r = await http
          .post(
            Uri.parse('$_serverUrl/command'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({
              if (command != null) 'command': command,
              if (text != null) 'text': text,
            }),
          )
          .timeout(const Duration(seconds: 6));
      final body = jsonDecode(r.body);
      if (body['ok'] == true) {
        final reply = (body['reply'] as List?)?.join(', ') ?? '';
        _setStatus('${body['command']} → $reply');
        setState(() => _online = true);
      } else {
        _setStatus('Failed: ${body['error'] ?? r.statusCode}');
      }
    } catch (e) {
      setState(() {
        _online = false;
        _status = 'Send failed: $e';
      });
    }
  }

  // ---- Voice ---------------------------------------------------------------
  Future<void> _toggleListening() async {
    if (!_speechReady) {
      _setStatus('Speech not available on this device');
      return;
    }
    if (_listening) {
      await _speech.stop();
      setState(() => _listening = false);
      return;
    }
    setState(() {
      _listening = true;
      _heard = '';
    });
    await _speech.listen(
      onResult: (result) {
        setState(() => _heard = result.recognizedWords);
        if (result.finalResult && result.recognizedWords.trim().isNotEmpty) {
          _send(text: result.recognizedWords); // server maps text -> command
        }
      },
      listenOptions: SpeechListenOptions(
        listenFor: const Duration(seconds: 6),
        pauseFor: const Duration(seconds: 2),
        partialResults: true,
        cancelOnError: true,
      ),
    );
  }

  // ---- UI ------------------------------------------------------------------
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Smart Home'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: _checkHealth,
            tooltip: 'Reconnect',
          ),
          IconButton(
            icon: const Icon(Icons.settings),
            onPressed: _openSettings,
            tooltip: 'Settings',
          ),
          IconButton(
            icon: const Icon(Icons.logout),
            tooltip: 'Log out',
            onPressed: () => Navigator.of(context).pushReplacement(
              MaterialPageRoute(builder: (_) => const LoginPage()),
            ),
          ),
        ],
        bottom: TabBar(
          controller: _tabs,
          tabs: const [
            Tab(icon: Icon(Icons.grid_view), text: 'Buttons'),
            Tab(icon: Icon(Icons.mic), text: 'Voice'),
          ],
        ),
      ),
      body: Column(
        children: [
          _statusBar(),
          Expanded(
            child: TabBarView(
              controller: _tabs,
              children: [_buttonsTab(), _voiceTab()],
            ),
          ),
        ],
      ),
    );
  }

  Widget _statusBar() {
    return Container(
      width: double.infinity,
      color: _online ? Colors.teal.shade900 : Colors.red.shade900,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
      child: Row(
        children: [
          Icon(_online ? Icons.cloud_done : Icons.cloud_off, size: 18),
          const SizedBox(width: 8),
          Expanded(child: Text(_status, overflow: TextOverflow.ellipsis)),
        ],
      ),
    );
  }

  Widget _buttonsTab() {
    final controls = [
      _Control('Light On', Icons.lightbulb, 'LIGHT_ON'),
      _Control('Light Off', Icons.lightbulb_outline, 'LIGHT_OFF'),
      _Control('Fan On', Icons.toys, 'FAN_ON'),
      _Control('Fan Off', Icons.toys_outlined, 'FAN_OFF'),
      _Control('Door Open', Icons.meeting_room, 'DOOR_OPEN'),
      _Control('Door Close', Icons.door_front_door, 'DOOR_CLOSE'),
    ];
    return GridView.count(
      crossAxisCount: 2,
      padding: const EdgeInsets.all(16),
      mainAxisSpacing: 16,
      crossAxisSpacing: 16,
      children: controls
          .map((c) => ElevatedButton(
                onPressed: () => _send(command: c.command),
                style: ElevatedButton.styleFrom(
                  backgroundColor: Colors.teal.shade700,
                  foregroundColor: Colors.white,
                ),
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Icon(c.icon, size: 40),
                    const SizedBox(height: 8),
                    Text(c.label, style: const TextStyle(fontSize: 16)),
                  ],
                ),
              ))
          .toList(),
    );
  }

  Widget _voiceTab() {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 24),
            child: Text(
              _heard.isEmpty ? 'Tap the mic and speak a command' : '"$_heard"',
              style: const TextStyle(fontSize: 20),
              textAlign: TextAlign.center,
            ),
          ),
          const SizedBox(height: 12),
          const Text(
            'e.g. "turn on the lights", "open the door"',
            style: TextStyle(color: Colors.white54),
          ),
          const SizedBox(height: 40),
          GestureDetector(
            onTap: _toggleListening,
            child: CircleAvatar(
              radius: 60,
              backgroundColor: _listening ? Colors.red : Colors.teal,
              child: Icon(_listening ? Icons.mic : Icons.mic_none, size: 60),
            ),
          ),
          const SizedBox(height: 20),
          Text(_listening ? 'Listening...' : 'Idle'),
        ],
      ),
    );
  }

  /// Probe a server URL's /health endpoint without changing app state.
  /// Returns a human-readable result line.
  Future<String> _testConnection(String url) async {
    try {
      final r = await http
          .get(Uri.parse('$url/health'))
          .timeout(const Duration(seconds: 4));
      final body = jsonDecode(r.body);
      if (r.statusCode == 200 && body['ok'] == true) {
        final port = body['port'] ??
            (body['simulate'] == true ? 'SIMULATE' : 'no Arduino');
        return 'OK — connected ($port)';
      }
      return 'Reached server but got status ${r.statusCode}';
    } catch (e) {
      return 'Failed: $e';
    }
  }

  Future<void> _openSettings() async {
    final controller = TextEditingController(text: _serverUrl);
    final userCtrl = TextEditingController(text: _username);
    final passCtrl = TextEditingController(text: _password);
    String? testResult;
    bool testOk = false;
    bool testing = false;

    final saved = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setLocal) => AlertDialog(
          title: const Text('Settings'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('Server', style: TextStyle(fontWeight: FontWeight.bold)),
                const SizedBox(height: 8),
                TextField(
                  controller: controller,
                  autocorrect: false,
                  decoration: const InputDecoration(
                    labelText: "PC's LAN IP / Server URL",
                    hintText: 'http://192.168.1.50:5000',
                    helperText: "Your PC's IP and the Flask port (5000)",
                  ),
                  keyboardType: TextInputType.url,
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    OutlinedButton.icon(
                      onPressed: testing
                          ? null
                          : () async {
                              setLocal(() {
                                testing = true;
                                testResult = null;
                              });
                              final res =
                                  await _testConnection(controller.text.trim());
                              setLocal(() {
                                testing = false;
                                testResult = res;
                                testOk = res.startsWith('OK');
                              });
                            },
                      icon: testing
                          ? const SizedBox(
                              width: 16,
                              height: 16,
                              child: CircularProgressIndicator(strokeWidth: 2),
                            )
                          : const Icon(Icons.wifi_tethering),
                      label: const Text('Test connection'),
                    ),
                  ],
                ),
                if (testResult != null) ...[
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Icon(
                        testOk ? Icons.check_circle : Icons.error,
                        color: testOk ? Colors.greenAccent : Colors.redAccent,
                        size: 18,
                      ),
                      const SizedBox(width: 6),
                      Expanded(child: Text(testResult!)),
                    ],
                  ),
                ],
                const Divider(height: 32),
                const Text('Login credentials',
                    style: TextStyle(fontWeight: FontWeight.bold)),
                const SizedBox(height: 8),
                TextField(
                  controller: userCtrl,
                  autocorrect: false,
                  enableSuggestions: false,
                  decoration: const InputDecoration(labelText: 'Username'),
                ),
                const SizedBox(height: 8),
                TextField(
                  controller: passCtrl,
                  obscureText: true,
                  decoration: const InputDecoration(labelText: 'Password'),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx, false),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(ctx, true),
              child: const Text('Save'),
            ),
          ],
        ),
      ),
    );

    if (saved == true) {
      final url = controller.text.trim();
      if (url.isNotEmpty) _saveUrl(url);
      final user = userCtrl.text.trim();
      final pass = passCtrl.text;
      if (user.isNotEmpty && pass.isNotEmpty) _saveCreds(user, pass);
    }
  }

  @override
  void dispose() {
    _tabs.dispose();
    super.dispose();
  }
}

class _Control {
  final String label;
  final IconData icon;
  final String command;
  const _Control(this.label, this.icon, this.command);
}
