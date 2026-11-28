const { useEffect, useState } = React;

function eventDate(value) {
  return new Intl.DateTimeFormat(undefined, { weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }).format(new Date(value));
}

function EventCard({ event, reasons }) {
  const image = event.banner ? <img src={event.banner} alt="" /> : <div style={{ height: '100%', background: 'radial-gradient(circle at 35% 30%, rgba(212,175,55,.26), transparent 55%), linear-gradient(145deg,#182442,#080d19)' }} />;
  return (
    <a className="event-card reveal" href={`/events/${event.slug}/`}>
      <div className="event-card-media">
        {image}
        <span className="event-badge">{event.category ? event.category.name : 'Event'}</span>
        {event.min_price !== null && event.min_price !== undefined && <span className="event-price">From {EventoraAPI.money(event.min_price, 'usd')}</span>}
      </div>
      <div className="event-card-body">
        <div className="event-date">{eventDate(event.start_datetime)}</div>
        <h3>{event.title}</h3>
        <p>{event.description}</p>
        {reasons && reasons.length > 0 && <div>{reasons.map((reason) => <span className="recommendation-reason" key={reason}>{reason}</span>)}</div>}
        <div className="event-meta">
          <span>{event.venue ? event.venue.city : 'Venue to be announced'}</span>
          <span className="event-sold">{event.is_sales_open ? 'Booking open' : 'Sales closed'}</span>
        </div>
      </div>
    </a>
  );
}

function Discovery() {
  const [events, setEvents] = useState([]);
  const [categories, setCategories] = useState([]);
  const [recommendations, setRecommendations] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadEvents = async (params = 'upcoming=true') => {
    setLoading(true);
    try {
      const data = await EventoraAPI.apiFetch('/api/events/?' + params);
      setEvents(data.results || []);
      const count = document.getElementById('result-count');
      if (count) count.textContent = `${data.count || 0} event(s) found`;
    } catch (error) {
      EventoraAPI.toast(error.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadEvents();
    EventoraAPI.apiFetch('/api/categories/interests/').then(setCategories).catch(() => {});
    EventoraAPI.apiFetch('/api/recommendations/').then((data) => {
      setRecommendations(data.results || []);
      const note = document.getElementById('recommendation-note');
      if (note && data.message) note.textContent = data.message;
    }).catch(() => {});
    const form = document.getElementById('filter-form');
    const onSubmit = (event) => {
      event.preventDefault();
      const formElement = event.target;
      const values = new FormData(formElement);
      const params = new URLSearchParams();
      ['q', 'category', 'location', 'date_from'].forEach((key) => {
        const value = String(values.get(key) || '').trim();
        if (value) params.set(key, value);
      });
      params.set('upcoming', 'true');
      loadEvents(params.toString());
    };
    if (form) form.addEventListener('submit', onSubmit);
    return () => { if (form) form.removeEventListener('submit', onSubmit); };
  }, []);

  const chooseCategory = (slug) => {
    const select = document.getElementById('category');
    if (select) select.value = slug;
    const form = document.getElementById('filter-form');
    if (form) {
      if (form.requestSubmit) form.requestSubmit();
      else form.dispatchEvent(new Event('submit', { cancelable: true }));
    }
  };

  const categoryStrip = (
    <div className="category-strip">
      <button type="button" className="category-pill active" onClick={() => chooseCategory('')}>All events</button>
      {categories.map((category) => (
        <button type="button" className="category-pill" key={category.id} onClick={() => chooseCategory(category.slug)}>{category.name}</button>
      ))}
    </div>
  );

  return (
    <React.Fragment>
      {ReactDOM.createPortal(categoryStrip, document.getElementById('category-strip'))}
      {ReactDOM.createPortal(
        recommendations.length > 0 ? recommendations.map((item) => <EventCard event={item.event} reasons={item.reasons} key={`rec-${item.event.id}`} />) : null,
        document.getElementById('recommendation-root')
      )}
      <React.Fragment>
        {events.length ? events.map((event) => <EventCard event={event} key={event.id} />) : !loading && <div className="empty-state">No events match these filters. Try broadening your search.</div>}
      </React.Fragment>
    </React.Fragment>
  );
}

function initThree() {
  const canvas = document.getElementById('hero-three');
  if (!canvas || !window.THREE) return;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(60, window.innerWidth / window.innerHeight, 0.1, 100);
  camera.position.z = 5.5;
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(window.innerWidth, window.innerHeight);

  const group = new THREE.Group();
  const gold = new THREE.MeshBasicMaterial({ color: 0xd4af37, wireframe: true, transparent: true, opacity: 0.55 });
  const silver = new THREE.MeshBasicMaterial({ color: 0x9fb0c9, wireframe: true, transparent: true, opacity: 0.25 });
  group.add(new THREE.Mesh(new THREE.IcosahedronGeometry(1.65, 1), gold));
  group.add(new THREE.Mesh(new THREE.TorusGeometry(2.2, 0.015, 8, 120), silver));
  scene.add(group);

  const positions = [];
  for (let i = 0; i < 420; i++) positions.push((Math.random() - 0.5) * 16, (Math.random() - 0.5) * 9, (Math.random() - 0.5) * 8);
  const stars = new THREE.BufferGeometry();
  stars.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  scene.add(new THREE.Points(stars, new THREE.PointsMaterial({ color: 0xd4af37, size: 0.025, transparent: true, opacity: 0.6 })));

  const animate = () => {
    requestAnimationFrame(animate);
    group.rotation.y += 0.0025;
    group.rotation.x = Math.sin(Date.now() * 0.0002) * 0.18;
    renderer.render(scene, camera);
  };
  animate();
  window.addEventListener('resize', () => {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
  });
}

initThree();
ReactDOM.createRoot(document.getElementById('event-root')).render(<Discovery />);
