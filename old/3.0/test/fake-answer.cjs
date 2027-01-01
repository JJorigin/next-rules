const assert = require('node:assert/strict');
module.exports = async function fakeAnswer(h, port, domain, ipv6 = false) {
  const {udpServer, bind, close, host} = h;
  const question = Buffer.concat([
    Buffer.from([0x12, 0x34, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0]),
    ...domain.split('.').map(label => Buffer.concat([Buffer.from([label.length]), Buffer.from(label)])),
    Buffer.from([0, 0, ipv6 ? 28 : 1, 0, 1])
  ]);
  const socket = udpServer();
  await bind(socket, 'bind');
  try {
    const answer = await new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(Error('Fake-IP DNS listener timed out')), 3500);
      socket.once('message', message => {clearTimeout(timer);resolve(message);});
      socket.once('error', error => {clearTimeout(timer);reject(error);});
      socket.send(question, port, host);
    });
    assert.ok(answer.length > question.length && answer.readUInt16BE(0) === 0x1234 && answer.readUInt16BE(6) === 1,
      'expected one IPv' + (ipv6 ? '6' : '4') + ' Fake-IP answer for ' + domain);
    if (!ipv6) {
      const bytes = answer.subarray(-4);
      assert.deepEqual([...bytes.subarray(0, 2)], [198, 18], 'an IPv4 fake address was returned');
      return [...bytes].join('.');
    }
    const bytes = answer.subarray(-16);
    assert.equal(bytes.subarray(0, 8).toString('hex'), 'fdfedcba98760000', 'an IPv6 fake address was returned');
    const sections = [];
    for (let index = 0; index < bytes.length; index += 2) sections.push(bytes.readUInt16BE(index).toString(16));
    return '[' + sections.join(':') + ']';
  } finally {
    await close(socket);
  }
};
