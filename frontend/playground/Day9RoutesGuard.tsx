import { useState } from "react";
import {
  BrowserRouter,
  Link,
  Navigate,
  Outlet,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from "react-router-dom";
import "./Day9RoutesGuard.css";

const BASE_PATH = "/playground/day9-routes";

type RouteGuardProps = {
  isSignedIn: boolean;
};

function RequireSignIn({ isSignedIn }: RouteGuardProps) {
  const location = useLocation();

  if (!isSignedIn) {
    return (
      <Navigate
        to={`${BASE_PATH}/login`}
        replace
        state={{ from: location.pathname }}
      />
    );
  }

  return <Outlet />;
}

function DemoLayout({
  isSignedIn,
  onSignIn,
  onSignOut,
}: RouteGuardProps & { onSignIn: () => void; onSignOut: () => void }) {
  return (
    <main className="day9-routes">
      <header className="day9-routes-topbar">
        <Link className="day9-routes-brand" to={`${BASE_PATH}/public`}>
          <span className="day9-routes-mark">A</span>
          Atlas Copilot
        </Link>
        <Link className="day9-routes-home" to="/">
          Back to chat
        </Link>
        <a className="day9-routes-home" href="/playground/day9-api">
          Direct API call
        </a>
      </header>

      <section className="day9-routes-content">
        <p className="day9-routes-eyebrow">DAY 9 · ROUTING DEMO</p>
        <h1>Routes and a guard</h1>
        <p className="day9-routes-lead">
          Visit public pages freely. The private page redirects you to sign in
          until the mock session is enabled.
        </p>

        <div className="day9-routes-card">
          <nav className="day9-routes-nav" aria-label="Demo routes">
            <Link to={`${BASE_PATH}/public`}>Public page</Link>
            <Link to={`${BASE_PATH}/private`}>Private page</Link>
            {isSignedIn ? (
              <button type="button" onClick={onSignOut}>
                Sign out
              </button>
            ) : (
              <Link to={`${BASE_PATH}/login`}>Sign in</Link>
            )}
          </nav>

          <div className="day9-routes-page">
            <Routes>
              <Route path={BASE_PATH} element={<Outlet />}>
                <Route index element={<Navigate to="public" replace />} />
                <Route
                  path="public"
                  element={
                    <DemoPage
                      title="Public page"
                      route={`${BASE_PATH}/public`}
                      description="This route is available without signing in."
                      tone="public"
                    />
                  }
                />
                <Route
                  path="login"
                  element={
                    <LoginPage
                      isSignedIn={isSignedIn}
                      onSignIn={onSignIn}
                    />
                  }
                />
                <Route element={<RequireSignIn isSignedIn={isSignedIn} />}>
                  <Route
                    path="private"
                    element={
                      <DemoPage
                        title="Private page"
                        route={`${BASE_PATH}/private`}
                        description="You can see this route because the mock session is signed in."
                        tone="private"
                      />
                    }
                  />
                </Route>
                <Route
                  path="*"
                  element={
                    <DemoPage
                      title="Route not found"
                      route="404"
                      description="Choose one of the demo routes above."
                      tone="public"
                    />
                  }
                />
              </Route>
            </Routes>
          </div>
        </div>

        <aside className="day9-routes-note">
          <strong>Guard behavior</strong>
          <code>RequireSignIn</code> checks the mock session and redirects
          unauthenticated visitors to the sign-in route, preserving the
          requested destination. This is a frontend teaching demo, not
          production authentication or authorization.
        </aside>
      </section>
    </main>
  );
}

function DemoPage({
  title,
  route,
  description,
  tone,
}: {
  title: string;
  route: string;
  description: string;
  tone: "public" | "private";
}) {
  return (
    <article className={`day9-routes-result day9-${tone}`}>
      <span className="day9-route-badge">{tone} route</span>
      <h2>{title}</h2>
      <p>{description}</p>
      <div className="day9-route-detail">
        Current route <code>{route}</code>
      </div>
    </article>
  );
}

function LoginPage({
  isSignedIn,
  onSignIn,
}: RouteGuardProps & { onSignIn: () => void }) {
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;

  if (isSignedIn) {
    return <Navigate to={from ?? `${BASE_PATH}/private`} replace />;
  }

  function signIn() {
    onSignIn();
    navigate(from ?? `${BASE_PATH}/private`, { replace: true });
  }

  return (
    <article className="day9-routes-result day9-login">
      <span className="day9-route-badge">public route</span>
      <h2>Sign in to continue</h2>
      <p>
        The guard sent you here because the private route needs a signed-in
        session.
      </p>
      <button className="day9-sign-in" type="button" onClick={signIn}>
        Sign in for this demo
      </button>
    </article>
  );
}

export default function Day9RoutesGuard() {
  const [isSignedIn, setIsSignedIn] = useState(false);

  return (
    <BrowserRouter>
      <DemoLayout
        isSignedIn={isSignedIn}
        onSignIn={() => setIsSignedIn(true)}
        onSignOut={() => setIsSignedIn(false)}
      />
    </BrowserRouter>
  );
}
