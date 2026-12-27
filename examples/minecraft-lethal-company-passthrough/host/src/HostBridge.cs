using System;
using GameNetcodeStuff;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace LethalCraft
{
	/// <summary>
	/// The host's runtime: every frame, tell the guest where Lethal Company's player camera is.
	///
	/// Per docs/CONTRACT.md, Lethal Company owns the player and the camera, so the pose sent here is
	/// authoritative and Minecraft renders from it. The axis conversion lives here:
	/// Unity is Y-up with +Z forward and yaw clockwise seen from above; Minecraft is Y-up with +Z as its
	/// yaw-0 direction and the same clockwise yaw, but its +Z is the opposite world direction to Unity's
	/// +Z after the Z mirror MC = (U.x, U.y, -U.z). That mirror gives yaw_MC = yaw_U + 180 (mod 360) and
	/// pitch_MC = pitch_U (both positive = looking down). Roll is sent with a flipped sign, unverified.
	/// The `dump` command in DevBridge prints raw and converted values plus a forward-vector check.
	/// </summary>
	public sealed class HostBridge : MonoBehaviour
	{
		public HostLink Link;
		public Compositor Compositor;

		public long FramesSent;
		public long FramesWithoutCamera;
		/// <summary>When set, the bridge stops sending poses so a fixed dev pose can be held.</summary>
		public bool Holding { get; private set; }

		private long _hostFrame;
		private Camera _lastCam;

		public void Init(HostLink link, Compositor compositor)
		{
			Link = link;
			Compositor = compositor;
		}

		public void SetHold(bool holding)
		{
			Holding = holding;
			LethalCraftPlugin.LogInfo("host hold " + (holding ? "on (poses paused)" : "off"));
		}

		private void OnEnable()
		{
			Application.onBeforeRender -= OnBeforeRender;
			Application.onBeforeRender += OnBeforeRender;
		}

		private void OnDisable()
		{
			Application.onBeforeRender -= OnBeforeRender;
		}

		private void Update()
		{
			// Drain guest messages every frame even before the first render callback.
			DrainLink();
		}

		private void OnBeforeRender()
		{
			DrainLink();
			if (Link == null || !Link.Connected || Holding) return;

			var cam = PlayerCamera();
			if (cam == null)
			{
				FramesWithoutCamera++;
				return;
			}

			if (cam != _lastCam)
			{
				_lastCam = cam;
				LethalCraftPlugin.LogInfo("host camera: " + CameraPath(cam) + " fov " + cam.fieldOfView.ToString("F1"));
			}

			SendPose(cam);
		}

		private void DrainLink()
		{
			if (Link == null) return;
			Link.Drain(OnGuestMessage);
		}

		private void OnGuestMessage(JObject m)
		{
			var t = m["t"]?.ToString();
			switch (t)
			{
				case "hello":
				{
					var shm = m["shm"]?.ToString();
					if (!string.IsNullOrEmpty(shm) && Link != null)
					{
						Link.GuestShm = shm;
					}
					// A guest (re)start is a fresh mapping to open: drop the old view and reopen by name.
					Compositor?.ResetReader();
					var pid = m["pid"]?.ToObject<int>() ?? 0;
					if (Link != null) Link.GuestPid = pid;
					LethalCraftPlugin.LogInfo("guest hello: shm " + shm + ", pid " + pid);
					break;
				}
				case "bye":
					LethalCraftPlugin.LogInfo("guest said goodbye: " + (m["reason"]?.ToString() ?? ""));
					break;
			}
		}

		/// <summary>The camera Lethal Company currently renders the local player through, or null outside a game.</summary>
		public static Camera PlayerCamera()
		{
			try
			{
				var gnm = GameNetworkManager.Instance;
				if (gnm == null) return null;
				PlayerControllerB pc = gnm.localPlayerController;
				if (pc == null) return null;
				var cam = pc.gameplayCamera;
				if (cam == null || !cam.gameObject.activeInHierarchy) return null;
				return cam;
			}
			catch
			{
				return null;
			}
		}

		private static string CameraPath(Camera cam)
		{
			var p = cam.transform;
			var s = cam.name;
			var depth = 0;
			while (p.parent != null && depth < 6)
			{
				p = p.parent;
				s = p.name + "/" + s;
				depth++;
			}
			return s;
		}

		/// <summary>Unity world camera pose -> Minecraft camera pose, per docs/CONTRACT.md.</summary>
		public static void Convert(Transform t, out double x, out double y, out double z,
			out float yaw, out float pitch, out float roll)
		{
			var pos = t.position;
			var e = t.eulerAngles;
			x = pos.x;
			y = pos.y;
			z = -pos.z;
			yaw = Mathf.Repeat(e.y + 180f, 360f);
			pitch = NormalizeAxis(e.x);
			roll = -NormalizeAxis(e.z);
		}

		/// <summary>Convert a Unity direction vector (e.g. transform.forward) to the Minecraft yaw/pitch it implies.</summary>
		public static void ForwardToAngles(Vector3 forward, out float yaw, out float pitch)
		{
			var fx = forward.x;
			var fy = forward.y;
			var fz = -forward.z;
			yaw = Mathf.Repeat(Mathf.Atan2(-fx, fz) * Mathf.Rad2Deg, 360f);
			pitch = -Mathf.Asin(Mathf.Clamp(fy, -1f, 1f)) * Mathf.Rad2Deg;
		}

		/// <summary>Unity euler x/z come back 0..360; return -180..180.</summary>
		public static float NormalizeAxis(float deg)
		{
			return Mathf.DeltaAngle(0f, deg);
		}

		private void SendPose(Camera cam)
		{
			var t = cam.transform;
			double x, y, z;
			float yaw, pitch, roll;
			Convert(t, out x, out y, out z, out yaw, out pitch, out roll);
			var message = new JObject
			{
				["t"] = "cam",
				["f"] = _hostFrame++,
				["p"] = new JArray(x, y, z),
				["r"] = new JArray(yaw, pitch, roll),
				["fov"] = cam.fieldOfView,
				["fp"] = true,
				["pl"] = new JArray(x, y, z),
				["h"] = yaw
			};
			Link.Send(message);
			FramesSent++;
		}

		/// <summary>One-line state dump for the dev bridge and the log.</summary>
		public string Pose()
		{
			var cam = PlayerCamera();
			if (cam == null)
			{
				return "no player camera (in menu or not spawned) framesWithoutCamera " + FramesWithoutCamera;
			}

			var t = cam.transform;
			var p = t.position;
			var e = t.eulerAngles;
			double x, y, z;
			float yaw, pitch, roll;
			Convert(t, out x, out y, out z, out yaw, out pitch, out roll);
			float vyaw, vpitch;
			ForwardToAngles(t.forward, out vyaw, out vpitch);
			return string.Format(System.Globalization.CultureInfo.InvariantCulture,
				"cam '{0}' raw pos ({1:F3},{2:F3},{3:F3}) euler ({4:F2},{5:F2},{6:F2}) fov {7:F1} fwd ({8:F3},{9:F3},{10:F3}) | " +
				"mc pos ({11:F3},{12:F3},{13:F3}) yaw {14:F2} pitch {15:F2} roll {16:F2} | fwd-check yaw {17:F2} pitch {18:F2} | sent {19}",
				CameraPath(cam), p.x, p.y, p.z, e.x, e.y, e.z, cam.fieldOfView,
				t.forward.x, t.forward.y, t.forward.z, x, y, z, yaw, pitch, roll, vyaw, vpitch, FramesSent);
		}
	}
}
