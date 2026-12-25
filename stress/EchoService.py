import Pyjoyment


class EchoService(Pyjoyment.object):
    def startup(self):
        r = self.routes

        @r.websocket('/echo')
        def echo(c):
            c.on('message', lambda c, msg: c.send(f'echo: {msg}'))

        @r.websocket('/echo.json')
        def echo_json(c):
            c.on('json', lambda c, document: c.send({'json': document}))


new = EchoService.new
object = EchoService
