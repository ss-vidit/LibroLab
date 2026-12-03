"use strict";

// Local development defaults to this machine so nobody hits production by accident.
// The native Android app and the PythonAnywhere deployment use the live backend.
// Override for a LAN test with:  ?api=http://192.168.1.10:8765/api
(function () {
  const override = new URLSearchParams(location.search).get("api");
  const isNativeApp = Boolean(window.Capacitor || window.androidBridge);
  const isLiveSite = /(^|\.)pythonanywhere\.com$/i.test(location.hostname);

  window.LIBROLAB_API_BASE =
    override || (isNativeApp || isLiveSite ? "https://prateekss.pythonanywhere.com/api" : "");
})();
