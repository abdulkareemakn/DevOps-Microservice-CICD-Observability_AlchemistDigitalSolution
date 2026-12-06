import "@fontsource/domine/400.css";
import "@fontsource/domine/700.css";
import "@fontsource/ibm-plex-sans/400.css";
import "@fontsource/ibm-plex-sans/500.css";
import "@fontsource/ibm-plex-sans/600.css";
import "@fontsource/ibm-plex-mono/400.css";
import "@phosphor-icons/web/regular";
import "@phosphor-icons/web/bold";

import { render } from "@solidjs/web";

import App from "./App";
import "./styles.css";

render(() => <App />, document.getElementById("app")!);
