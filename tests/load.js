// k6 load test for the Load stage: 5 virtual users for 30 s, failing if
// 95% of requests are not answered within 1 s.
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  vus: 5,
  duration: '30s',
  thresholds: {
    http_req_duration: ['p(95)<1000'],
  },
};

export default function () {
  const reply = http.get('http://192.168.56.10/metrics');
  check(reply, { 'status 200': (r) => r.status === 200 });
}