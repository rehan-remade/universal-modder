using BepInEx;
using BepInEx.Logging;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace LethalCraft
{
	/// <summary>
	/// BepInEx 5 entry point for the host side: Lethal Company is the host, Minecraft Java is the guest.
	/// See docs/CONTRACT.md in the modding project for the cross-process contract.
	/// </summary>
	[BepInPlugin(Guid, "LethalCraft", Version)]
	public sealed class LethalCraftPlugin : BaseUnityPlugin
	{
		public const string Guid = "dev.lethalcraft";
		public const string Version = "0.1.0";

		public static LethalCraftPlugin Instance;
		public static ManualLogSource Log;

		private int _port = 25690;
		private bool _linkEnabled = true;

		private void Awake()
		{
			Instance = this;
			Log = Logger;

			_port = Config.Bind("Link", "Port", 25690, "TCP port on 127.0.0.1 where the Minecraft guest listens").Value;
			_linkEnabled = Config.Bind("Link", "Enabled", true, "Connect to the Minecraft guest at startup").Value;

			// BepInEx 5 injects itself into UnityEngine.Application's static constructor: plugin Awake runs
			// before the first scene exists. Do not build the runtime here (see Start).
			LogInfo("LethalCraft " + Version + " loaded (port " + _port + ", enabled " + _linkEnabled + ")");
		}

		// A DontDestroyOnLoad object created before the first scene loads is wiped when the first scene
		// arrives (observed: OnDestroy ran before Start and the link socket was disposed). Create the
		// runtime on the first live frame instead, and re-create it if anything ever destroys it.
		private void Start()
		{
			if (_linkEnabled) EnsureRuntime();
		}

		private void Update()
		{
			if (_linkEnabled && HostRuntime.Instance == null) EnsureRuntime();
		}

		private void EnsureRuntime()
		{
			if (!_linkEnabled || HostRuntime.Instance != null) return;
			var scene = SceneManager.GetActiveScene();
			var go = new GameObject("LethalCraftRuntime");
			go.hideFlags = HideFlags.HideAndDontSave; // same protection as BepInEx_Manager
			DontDestroyOnLoad(go);
			go.AddComponent<HostRuntime>().Init(_port);
			LogInfo("runtime object created (frame " + Time.frameCount + ", scene '" + scene.name + "')");
		}

		public static void LogInfo(string message)
		{
			if (Log != null) Log.LogInfo(message);
		}

		public static void LogWarning(string message)
		{
			if (Log != null) Log.LogWarning(message);
		}

		public static void LogError(string message)
		{
			if (Log != null) Log.LogError(message);
		}
	}
}
