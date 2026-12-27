using UnityEngine;

namespace LethalCraft
{
	/// <summary>
	/// Owns the persistent host-side components (link, bridge, compositor, dev bridge). Created from the
	/// BepInEx plugin's Awake and marked DontDestroyOnLoad, so it survives Lethal Company's scene loads.
	/// </summary>
	public sealed class HostRuntime : MonoBehaviour
	{
		public static HostRuntime Instance;

		public HostLink Link;
		public HostBridge Bridge;
		public Compositor Compositor;
		public DevBridge Dev;
		public int Port;

		public void Init(int port)
		{
			Instance = this;
			Port = port;
			Link = new HostLink(port);
			Bridge = gameObject.AddComponent<HostBridge>();
			Compositor = gameObject.AddComponent<Compositor>();
			Dev = gameObject.AddComponent<DevBridge>();
			Bridge.Init(Link, Compositor);
			Compositor.Init(Link);
			Dev.Init(this);
			Link.Start();
			LethalCraftPlugin.LogInfo($"runtime init: port {port}, scene '{UnityEngine.SceneManagement.SceneManager.GetActiveScene().name}', hideFlags {gameObject.hideFlags}");
		}

		private void OnEnable()
		{
			LethalCraftPlugin.LogInfo("runtime OnEnable (frame " + Time.frameCount + ")");
		}

		private void OnDisable()
		{
			LethalCraftPlugin.LogInfo("runtime OnDisable (frame " + Time.frameCount + ", activeInHierarchy " + gameObject.activeInHierarchy + ", scene '" + gameObject.scene.name + "')");
		}

		private void Update()
		{
			if (Dev != null) Dev.Poll();
		}

		private void OnDestroy()
		{
			LethalCraftPlugin.LogWarning("runtime OnDestroy (frame " + Time.frameCount + ", scene '" + gameObject.scene.name + "')\n" + System.Environment.StackTrace);
			Link?.Dispose();
			Compositor?.DisposeReader();
			if (Instance == this) Instance = null;
		}
	}
}
