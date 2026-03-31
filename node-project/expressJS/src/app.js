import express from 'express';
import cors from 'cors';

const app = express();
app.use(cors());
app.use(express.json());

app.use ('/api', (req, res) => {
  res.json({ message: 'Hello from the API!' });
});

export default app;