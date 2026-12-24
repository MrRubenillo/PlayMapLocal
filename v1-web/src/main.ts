import './styles.css';
import { mountControlView } from './views/controlView';
import { mountProjectorView } from './views/projectorView';

const app = document.getElementById('app');

if (app) {
  const params = new URLSearchParams(window.location.search);
  const view = params.get('view');
  if (view === 'output') {
    document.title = 'PlayMap Local — Proyector';
    mountProjectorView(app);
  } else {
    document.title = 'PlayMap Local — Control';
    mountControlView(app);
  }
}
